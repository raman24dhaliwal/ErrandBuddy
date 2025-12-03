from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from database import db
from models import Report, User, Task, Ride, Message, EmailOTP
from datetime import datetime, timedelta

bp = Blueprint("reports", __name__, url_prefix="/reports")


def _require_admin(user_id: int):
    user = User.query.get(user_id)
    if not user or not user.is_admin:
        return None
    return user


@bp.route("", methods=["POST"])
@jwt_required()
def create_report():
    user_id = int(get_jwt_identity())
    data = request.get_json() or {}
    target_type = (data.get("target_type") or "").strip().lower()
    description = (data.get("description") or "").strip()
    target_id = data.get("target_id")
    reported_user_id = data.get("reported_user_id") or data.get("user_id") or data.get("other_user_id")
    message_id = data.get("message_id")
    context = (data.get("context") or "").strip()
    status = "open"

    if target_type not in ("task", "ride", "message", "user", "study"):
        return jsonify({"msg": "target_type must be one of: task, ride, message, user, study"}), 400

    # Auto-resolve reported_user_id and target existence
    if target_type == "task":
        if not target_id:
            return jsonify({"msg": "target_id required for task reports"}), 400
        task = Task.query.get(target_id)
        if not task:
            return jsonify({"msg": "Task not found"}), 404
        reported_user_id = reported_user_id or task.user_id
    elif target_type == "ride":
        if not target_id:
            return jsonify({"msg": "target_id required for ride reports"}), 400
        ride = Ride.query.get(target_id)
        if not ride:
            return jsonify({"msg": "Ride not found"}), 404
        reported_user_id = reported_user_id or ride.driver_id
    elif target_type == "study":
        if not target_id:
            return jsonify({"msg": "target_id required for study reports"}), 400
        try:
            from models.study_session import StudySession
            study = StudySession.query.get(target_id)
        except Exception:
            study = None
        if not study:
            return jsonify({"msg": "Study session not found"}), 404
        reported_user_id = reported_user_id or study.user_id if hasattr(study, "user_id") else reported_user_id
    elif target_type == "message":
        if not message_id and not target_id:
            return jsonify({"msg": "message_id required for message reports"}), 400
        mid = message_id or target_id
        msg = Message.query.get(mid)
        if not msg:
            return jsonify({"msg": "Message not found"}), 404
        target_id = msg.id
        reported_user_id = reported_user_id or msg.sender_id
    elif target_type == "user":
        if not reported_user_id and not target_id:
            return jsonify({"msg": "reported_user_id required for user reports"}), 400
        uid = reported_user_id or target_id
        target_id = uid
        user = User.query.get(uid)
        if not user:
            return jsonify({"msg": "User not found"}), 404
        reported_user_id = uid

    rpt = Report(
        reporter_id=user_id,
        reported_user_id=reported_user_id,
        target_type=target_type,
        target_id=target_id,
        message_id=message_id if target_type == "message" else None,
        description=description,
        context=context,
        status=status,
    )
    db.session.add(rpt)
    db.session.commit()
    return jsonify({"msg": "Report submitted", "report": rpt.to_dict()}), 201


@bp.route("/admin", methods=["GET"])
@jwt_required()
def list_reports_admin():
    user_id = int(get_jwt_identity())
    admin = _require_admin(user_id)
    if not admin:
        return jsonify({"msg": "Admin access required"}), 403

    status = (request.args.get("status") or "").strip().lower()
    q = Report.query
    if status in ("open", "resolved"):
        q = q.filter(Report.status == status)
    rows = (
        q.order_by(Report.created_at.desc())
        .limit(300)
        .all()
    )
    # Preload user names
    user_ids = set()
    for r in rows:
        if r.reporter_id:
            user_ids.add(r.reporter_id)
        if r.reported_user_id:
            user_ids.add(r.reported_user_id)
    users = {u.id: u for u in User.query.filter(User.id.in_(list(user_ids))).all()} if user_ids else {}

    payload = []
    for r in rows:
        item = r.to_dict()
        rep = users.get(r.reporter_id)
        target_u = users.get(r.reported_user_id)
        item["reporter"] = {"id": rep.id, "email": rep.email, "username": rep.username} if rep else None
        item["reported_user"] = {
            "id": target_u.id,
            "email": target_u.email,
            "username": target_u.username,
            "warning_count": getattr(target_u, "warning_count", 0),
            "suspension_until": target_u.suspension_until.isoformat() if getattr(target_u, "suspension_until", None) else None,
            "suspended_permanent": bool(getattr(target_u, "suspended_permanent", False)),
        } if target_u else None

        summary = ""
        if r.target_type == "task" and r.target_id:
            t = Task.query.get(r.target_id)
            summary = t.title if t else ""
        elif r.target_type == "ride" and r.target_id:
            rd = Ride.query.get(r.target_id)
            if rd:
                summary = f"{rd.origin} -> {rd.destination}"
        elif r.target_type == "message" and r.target_id:
            msg = Message.query.get(r.target_id)
            if msg:
                summary = (msg.content or "")[:140]
        elif r.target_type == "study" and r.target_id:
            try:
                from models.study_session import StudySession
                st = StudySession.query.get(r.target_id)
                if st:
                    summary = st.course or ""
            except Exception:
                pass
        item["target_summary"] = summary
        payload.append(item)
    return jsonify(payload)


@bp.route("/admin/action", methods=["POST"])
@jwt_required()
def admin_action():
    user_id = int(get_jwt_identity())
    admin = _require_admin(user_id)
    if not admin:
        return jsonify({"msg": "Admin access required"}), 403

    data = request.get_json() or {}
    action = (data.get("action") or "").strip().lower()
    target_type = (data.get("target_type") or "").strip().lower()
    target_id = data.get("target_id")
    reported_user_id = data.get("reported_user_id") or data.get("user_id")
    note = (data.get("note") or "").strip()
    report_id = data.get("report_id")

    if action not in (
        "warning",
        "temp_suspend",
        "perm_suspend",
        "ignore",
        "unban_user",
        "remove_warning",
        "verify_user",
    ):
        return jsonify({"msg": "Invalid action"}), 400

    # Resolve user for warning/suspension
    target_user = None
    if action in ("warning", "temp_suspend", "perm_suspend", "unban_user", "remove_warning", "verify_user"):
        if not reported_user_id:
            return jsonify({"msg": "reported_user_id required for this action"}), 400
        target_user = User.query.get(reported_user_id)
        if not target_user:
            return jsonify({"msg": "User not found"}), 404

    now = datetime.utcnow()
    action_taken = action

    def _delete_content_if_applicable():
        if target_type == "task" and target_id:
            task = Task.query.get(target_id)
            if task:
                Message.query.filter(Message.task_id == task.id).delete(synchronize_session=False)
                db.session.delete(task)
        if target_type == "ride" and target_id:
            ride = Ride.query.get(target_id)
            if ride:
                db.session.delete(ride)

    result_user = None
    if action == "warning":
        target_user.warning_count = (target_user.warning_count or 0) + 1
        target_user.last_warning_note = note
        target_user.last_warning_at = now
        _delete_content_if_applicable()
        result_user = target_user.to_dict()
    elif action == "temp_suspend":
        target_user.suspended_permanent = False
        target_user.suspension_until = now + timedelta(days=7)
        target_user.suspension_note = note or "Temporary suspension applied"
        _delete_content_if_applicable()
        result_user = target_user.to_dict()
    elif action == "perm_suspend":
        target_user.suspended_permanent = True
        target_user.suspension_until = None
        target_user.suspension_note = note or "Permanent suspension applied"
        _delete_content_if_applicable()
        result_user = target_user.to_dict()
    elif action == "ignore":
        action_taken = "ignored"
    elif action == "unban_user":
        target_user.suspended_permanent = False
        target_user.suspension_until = None
        target_user.suspension_note = ""
        result_user = target_user.to_dict()
    elif action == "remove_warning":
        target_user.warning_count = max((target_user.warning_count or 0) - 1, 0)
        result_user = target_user.to_dict()
    elif action == "verify_user":
        otp = EmailOTP.query.filter_by(user_id=target_user.id).first()
        if not otp:
            otp = EmailOTP(user_id=target_user.id, verified=True, expires_at=None, code_hash="manual")
            db.session.add(otp)
        else:
            otp.verified = True
        result_user = target_user.to_dict()

    # Resolve report if provided
    if report_id:
        rpt = Report.query.get(report_id)
        if rpt:
            rpt.status = "resolved"
            rpt.resolved_at = now
            rpt.action_taken = action_taken
            rpt.admin_note = note

    db.session.commit()
    return jsonify({"msg": "Action applied", "user": result_user, "action": action_taken})

from flask import Blueprint, request, jsonify
from database import db
from models.user import User
from models.email_otp import EmailOTP
from flask_jwt_extended import jwt_required, get_jwt_identity

bp = Blueprint("users", __name__, url_prefix="/users")


def _require_admin(user_id: int):
    user = User.query.get(user_id)
    if not user or not user.is_admin:
        return None
    return user

@bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    user_id = int(get_jwt_identity())
    user = User.query.get_or_404(user_id)
    return jsonify(user.to_dict())

@bp.route("/<int:user_id>", methods=["GET"])
def get_user(user_id):
    user = User.query.get_or_404(user_id)
    return jsonify(user.to_dict())

@bp.route("/me", methods=["PUT"])
@jwt_required()
def update_profile():
    user_id = int(get_jwt_identity())
    user = User.query.get_or_404(user_id)
    data = request.get_json() or {}
    user.username = data.get("username", user.username)
    user.first_name = data.get("first_name", user.first_name)
    user.last_name = data.get("last_name", user.last_name)
    user.bio = data.get("bio", user.bio)
    db.session.commit()
    return jsonify({"msg": "Profile updated", "user": user.to_dict()})


@bp.route("/admin/list", methods=["GET"])
@jwt_required()
def admin_list_users():
    user_id = int(get_jwt_identity())
    admin = _require_admin(user_id)
    if not admin:
        return jsonify({"msg": "Admin access required"}), 403
    users = User.query.order_by(User.id.asc()).all()
    payload = []
    for u in users:
        otp = EmailOTP.query.filter_by(user_id=u.id).first()
        verified = bool(otp.verified) if otp else False
        item = {
            "id": u.id,
            "email": u.email,
            "username": u.username,
            "first_name": u.first_name,
            "last_name": u.last_name,
            "warning_count": u.warning_count or 0,
            "suspension_until": u.suspension_until.isoformat() if getattr(u, "suspension_until", None) else None,
            "suspended_permanent": bool(getattr(u, "suspended_permanent", False)),
            "is_admin": bool(u.is_admin),
            "verified": verified,
        }
        payload.append(item)
    return jsonify(payload)

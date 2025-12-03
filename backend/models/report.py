from datetime import datetime
from database import db


class Report(db.Model):
    __tablename__ = "reports"

    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    reported_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    target_type = db.Column(db.String(30), nullable=False)  # task, ride, message, user
    target_id = db.Column(db.Integer, nullable=True)
    message_id = db.Column(db.Integer, nullable=True)
    description = db.Column(db.String(500), default="")
    context = db.Column(db.String(80), default="")  # e.g., chat/task/ride
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default="open")  # open, resolved
    resolved_at = db.Column(db.DateTime, nullable=True)
    action_taken = db.Column(db.String(50), default="")
    admin_note = db.Column(db.String(500), default="")

    def to_dict(self):
        return {
            "id": self.id,
            "reporter_id": self.reporter_id,
            "reported_user_id": self.reported_user_id,
            "target_type": self.target_type,
            "target_id": self.target_id,
            "message_id": self.message_id,
            "description": self.description,
            "context": self.context,
            "created_at": self.created_at.isoformat(),
            "status": self.status,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "action_taken": self.action_taken,
            "admin_note": self.admin_note,
        }

from datetime import datetime
from database import db


class ChatClear(db.Model):
    """Stores when a user cleared a conversation so we can hide older messages for them
    without deleting history from the database.
    """

    __tablename__ = "chat_clears"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    other_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id"), nullable=True)
    cleared_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("user_id", "other_user_id", "task_id", name="uq_chat_clear_scope"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "other_user_id": self.other_user_id,
            "task_id": self.task_id,
            "cleared_at": self.cleared_at.isoformat() if self.cleared_at else None,
        }

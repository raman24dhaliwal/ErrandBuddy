from datetime import datetime
from database import db
from sqlalchemy.orm import relationship

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), nullable=False)
    first_name = db.Column(db.String(80), default="")
    last_name = db.Column(db.String(80), default="")
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    bio = db.Column(db.String(300), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_admin = db.Column(db.Boolean, default=False)
    warning_count = db.Column(db.Integer, default=0)
    last_warning_note = db.Column(db.String(500), default="")
    last_warning_at = db.Column(db.DateTime, nullable=True)
    suspension_until = db.Column(db.DateTime, nullable=True)
    suspension_note = db.Column(db.String(500), default="")
    suspended_permanent = db.Column(db.Boolean, default=False)

    # Tasks created by this user
    tasks = relationship("Task", foreign_keys="Task.user_id", backref="owner", lazy=True)
    # Tasks accepted by this user
    assigned_tasks = relationship("Task", foreign_keys="Task.assignee_id", backref="assignee", lazy=True)
    sent_messages = db.relationship("Message", backref="sender", foreign_keys="Message.sender_id", lazy=True)
    received_messages = db.relationship("Message", backref="receiver", foreign_keys="Message.receiver_id", lazy=True)
    rides = db.relationship("Ride", backref="driver", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "email": self.email,
            "bio": self.bio,
            "created_at": self.created_at.isoformat(),
            "is_admin": bool(self.is_admin),
            "warning_count": self.warning_count or 0,
            "last_warning_note": self.last_warning_note or "",
            "last_warning_at": self.last_warning_at.isoformat() if self.last_warning_at else None,
            "suspension_until": self.suspension_until.isoformat() if self.suspension_until else None,
            "suspension_note": self.suspension_note or "",
            "suspended_permanent": bool(self.suspended_permanent),
        }

"""User account."""

from datetime import datetime

from app.extensions import db


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    display_name = db.Column(db.String(120), nullable=True)
    # customer | agent | admin — used by customer support RBAC
    role = db.Column(db.String(32), nullable=False, default="customer", index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    team_memberships = db.relationship(
        "TeamMember",
        back_populates="user",
        foreign_keys="TeamMember.user_id",
        cascade="all, delete-orphan",
    )
    notifications = db.relationship(
        "Notification",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<User {self.email}>"

"""Promote support roles from environment (comma-separated emails)."""

import os

from app.extensions import db
from app.models.user import User


def bootstrap_support_roles(app) -> None:
    """Set roles for configured emails (idempotent, safe for development)."""
    with app.app_context():
        for raw, role in (
            (app.config.get("SUPPORT_ADMIN_EMAILS", ""), "admin"),
            (app.config.get("SUPPORT_AGENT_EMAILS", ""), "agent"),
        ):
            for part in raw.split(","):
                email = part.strip().lower()
                if not email:
                    continue
                user = User.query.filter_by(email=email).first()
                if user and user.role != role:
                    # Admins should not be downgraded by agent list overlap; process admins first.
                    if role == "agent" and user.role == "admin":
                        continue
                    user.role = role
        db.session.commit()

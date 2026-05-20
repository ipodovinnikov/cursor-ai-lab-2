"""Project belongs to a team."""

from datetime import datetime

from sqlalchemy import Index

from app.extensions import db


class Project(db.Model):
    __tablename__ = "projects"
    __table_args__ = (Index("ix_projects_team_name", "team_id", "name"),)

    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey("teams.id"), nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    team = db.relationship("Team", back_populates="projects")
    created_by = db.relationship("User", foreign_keys=[created_by_id])
    tasks = db.relationship(
        "Task",
        back_populates="project",
        cascade="all, delete-orphan",
    )

"""REST API blueprints."""

from flask import Blueprint

from app.api import auth, notifications, projects, support, tasks, teams

api_v1 = Blueprint("api_v1", __name__, url_prefix="/api/v1")

api_v1.register_blueprint(auth.bp)
api_v1.register_blueprint(teams.bp)
api_v1.register_blueprint(projects.bp)
api_v1.register_blueprint(tasks.bp)
api_v1.register_blueprint(notifications.bp)
api_v1.register_blueprint(support.bp)


def register_blueprints(app) -> None:
    app.register_blueprint(api_v1)

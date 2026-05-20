"""Flask application factory."""

import os
from typing import Optional

from flasgger import Swagger
from flask import Flask, jsonify

from app.api import register_blueprints
from app.celery_app import init_celery
from app.config import config_by_name
from app.errors import register_error_handlers
from app.extensions import cache, db, jwt, limiter, ma, socketio


def create_app(config_name: Optional[str] = None) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__, instance_relative_config=True)
    app.url_map.strict_slashes = False

    cfg_name = config_name or os.environ.get("FLASK_ENV", "development")
    app.config.from_object(config_by_name.get(cfg_name, config_by_name["default"]))

    # TestingConfig binds SQLALCHEMY_DATABASE_URI at import time; pytest monkeypatch
    # sets DATABASE_URL later — always prefer the live env for tests.
    if app.config.get("TESTING"):
        testing_db = os.environ.get("DATABASE_URL")
        if testing_db:
            app.config["SQLALCHEMY_DATABASE_URI"] = testing_db

    os.makedirs(app.instance_path, exist_ok=True)
    if not os.environ.get("DATABASE_URL"):
        app.config["SQLALCHEMY_DATABASE_URI"] = (
            "sqlite:///" + os.path.join(app.instance_path, "app.db")
        )

    register_error_handlers(app)

    db.init_app(app)
    ma.init_app(app)
    jwt.init_app(app)
    limiter.init_app(app)

    cache_config = {
        "CACHE_TYPE": app.config.get("CACHE_TYPE", "SimpleCache"),
        "CACHE_DEFAULT_TIMEOUT": int(app.config.get("CACHE_DEFAULT_TIMEOUT", 300)),
    }
    if app.config.get("CACHE_TYPE") == "RedisCache":
        cache_config["CACHE_REDIS_URL"] = app.config.get("CACHE_REDIS_URL") or "redis://localhost:6379/0"
    cache.init_app(app, config=cache_config)

    init_celery(app)

    cors = os.environ.get("SOCKETIO_CORS_ORIGINS", "*")
    cors_origins = [o.strip() for o in cors.split(",") if o.strip()]
    socketio.init_app(app, async_mode="threading", cors_allowed_origins=cors_origins or "*")

    from . import socket_events  # noqa: F401  # register Socket.IO handlers

    swagger_config = {
        "headers": [],
        "specs": [
            {
                "endpoint": "apispec",
                "route": "/apispec.json",
            }
        ],
        "static_url_path": "/flasgger_static",
        "swagger_ui": True,
        "specs_route": "/apidocs/",
    }
    template = {
        "swagger": "2.0",
        "info": {
            "title": "Task Management API",
            "description": (
                "Task management, customer support ticketing (RBAC, audit trail, admin dashboard), "
                "teams/projects/tasks, JWT, rate limits, and Socket.IO notifications."
            ),
            "version": "1.0.0",
        },
        "tags": [
            {"name": "Auth", "description": "Registration, login, profile"},
            {"name": "Teams", "description": "Teams and membership"},
            {"name": "Projects", "description": "Projects within teams"},
            {"name": "Tasks", "description": "Tasks and comments"},
            {"name": "Notifications", "description": "User notifications"},
            {"name": "Support", "description": "Customer support tickets and admin"},
            {"name": "System", "description": "Health and meta"},
        ],
        "securityDefinitions": {
            "Bearer": {
                "type": "apiKey",
                "name": "Authorization",
                "in": "header",
                "description": "JWT Authorization header using the Bearer scheme. Example: Bearer <access_token>",
            }
        },
    }
    Swagger(app, config=swagger_config, template=template)

    register_blueprints(app)

    @app.get("/health")
    def health():
        """
        Service health check
        ---
        tags:
          - System
        responses:
          200:
            description: OK
        """
        return jsonify(status="ok"), 200

    with app.app_context():
        db.create_all()
        from app.support.bootstrap import bootstrap_support_roles

        bootstrap_support_roles(app)

    return app

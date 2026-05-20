"""Celery application (lazy Flask app context per task)."""

import importlib
import os

from celery import Celery

celery_app = Celery(
    "cursor_ai_lab",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
    include=["app.tasks.workers"],
)


class FlaskContextTask(celery_app.Task):
    """Run tasks inside whichever Flask app last called ``init_celery``.

    The task class must stay stable across ``create_app`` calls: ``app.tasks.workers``
    is only imported once, so a per-factory ``ContextTask`` subclass would keep the
    first app bound while pytest spins up a new app per test.
    """

    abstract = True

    def __call__(self, *args, **kwargs):
        flask_app = getattr(celery_app, "flask_app", None)
        if flask_app is not None:
            with flask_app.app_context():
                return super().__call__(*args, **kwargs)
        return super().__call__(*args, **kwargs)


def init_celery(flask_app) -> Celery:
    """Bind Celery to Flask config and run tasks inside Flask app context."""
    celery_app.conf.update(
        broker_url=flask_app.config.get("CELERY_BROKER_URL", celery_app.conf.broker_url),
        result_backend=flask_app.config.get(
            "CELERY_RESULT_BACKEND", celery_app.conf.result_backend
        ),
        task_always_eager=flask_app.config.get("CELERY_TASK_ALWAYS_EAGER", False),
        task_eager_propagates=flask_app.config.get("CELERY_TASK_EAGER_PROPAGATES", False),
        broker_connection_retry_on_startup=not flask_app.testing,
    )
    celery_app.flask_app = flask_app  # type: ignore[attr-defined]
    celery_app.Task = FlaskContextTask
    importlib.import_module("app.tasks.workers")

    return celery_app

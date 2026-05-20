"""Centralized HTTP error handling and custom API errors."""

from http import HTTPStatus
from typing import Any, Dict, Optional

from flask import Flask, jsonify
from flask_jwt_extended.exceptions import JWTExtendedException
from marshmallow import ValidationError
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException


class ApiError(Exception):
    """Raise from views/services for consistent JSON error responses."""

    def __init__(
        self,
        status_code: int,
        message: str,
        *,
        errors: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.status_code = status_code
        self.message = message
        self.errors = errors


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ApiError)
    def handle_api_error(err: ApiError):
        body = {"message": err.message}
        if err.errors:
            body["errors"] = err.errors
        return jsonify(body), err.status_code

    @app.errorhandler(ValidationError)
    def handle_validation(err: ValidationError):
        return jsonify(message="Validation failed", errors=err.messages), 400

    @app.errorhandler(IntegrityError)
    def handle_integrity(_err: IntegrityError):
        return jsonify(message="Database constraint violation"), 409

    @app.errorhandler(JWTExtendedException)
    def handle_jwt(err: JWTExtendedException):
        return jsonify(message=str(err)), 401

    @app.errorhandler(HTTPException)
    def handle_http(err: HTTPException):
        if err.code is None:
            return jsonify(message="Server error"), 500
        return jsonify(message=err.description or err.name), err.code

    @app.errorhandler(Exception)
    def handle_unexpected(err: Exception):
        app.logger.exception("Unhandled error: %s", err)
        return jsonify(message="Internal server error"), 500


def not_found(message: str = "Resource not found") -> tuple:
    return jsonify(message=message), HTTPStatus.NOT_FOUND

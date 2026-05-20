"""Authentication routes (register, login, current user, profile)."""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.user import User
from app.schemas.user_schema import (
    register_schema,
    user_schema,
    user_update_schema,
)

bp = Blueprint("auth", __name__, url_prefix="/auth")


@bp.post("/register")
def register():
    """
    Register a new user
    ---
    tags:
      - Auth
    consumes:
      - application/json
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - email
            - password
          properties:
            email:
              type: string
              format: email
            password:
              type: string
              minLength: 10
            display_name:
              type: string
    responses:
      201:
        description: User created
      400:
        description: Validation error or email already registered
    """
    payload = request.get_json() or {}
    errors = register_schema.validate(payload)
    if errors:
        return jsonify(errors=errors), 400

    data = register_schema.load(payload)
    if User.query.filter_by(email=data["email"]).first():
        return jsonify(message="Email already registered"), 400

    user = User(
        email=data["email"],
        password_hash=generate_password_hash(
            data["password"],
            method="pbkdf2:sha256",
        ),
        display_name=data.get("display_name"),
        role="customer",
    )
    db.session.add(user)
    db.session.commit()

    return jsonify(user=user_schema.dump(user)), 201


@bp.post("/login")
def login():
    """
    Obtain JWT access token
    ---
    tags:
      - Auth
    consumes:
      - application/json
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - email
            - password
          properties:
            email:
              type: string
              format: email
            password:
              type: string
    responses:
      200:
        description: Access token issued
      401:
        description: Invalid credentials
    """
    payload = request.get_json() or {}
    email = payload.get("email")
    password = payload.get("password")
    if not email or not password:
        return jsonify(message="email and password required"), 400

    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify(message="Invalid email or password"), 401

    token = create_access_token(identity=str(user.id))
    return jsonify(access_token=token), 200


@bp.get("/me")
@jwt_required()
def me():
    """
    Current authenticated user
    ---
    tags:
      - Auth
    security:
      - Bearer: []
    responses:
      200:
        description: Current user
      401:
        description: Missing or invalid token
    """
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    if not user:
        return jsonify(message="User not found"), 404
    return jsonify(user=user_schema.dump(user)), 200


@bp.patch("/me")
@jwt_required()
def update_me():
    """
    Update current user profile
    ---
    tags:
      - Auth
    security:
      - Bearer: []
    """
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    if not user:
        return jsonify(message="User not found"), 404
    payload = request.get_json() or {}
    data = user_update_schema.load(payload, partial=True)
    if not data:
        return jsonify(message="No fields to update"), 400
    if "display_name" in data:
        user.display_name = data["display_name"]
    db.session.commit()
    return jsonify(user=user_schema.dump(user)), 200

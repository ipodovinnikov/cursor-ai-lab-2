"""Socket.IO connection handling (JWT in handshake auth)."""

from flask import request
from flask_jwt_extended import decode_token
from flask_socketio import disconnect, join_room

from app.extensions import socketio
from app.services.notifications import user_room


@socketio.on("connect")
def handle_connect(auth):
    """
    Client should connect with:
      socketio.connect(url, auth={'token': '<JWT access token>'})
    """
    token = None
    if isinstance(auth, dict):
        token = auth.get("token")
    if not token:
        token = request.args.get("token")
    if not token:
        disconnect()
        return False
    try:
        decoded = decode_token(token)
        user_id = int(decoded["sub"])
    except Exception:
        disconnect()
        return False
    join_room(user_room(user_id))
    return True


@socketio.on("disconnect")
def handle_disconnect():
    pass

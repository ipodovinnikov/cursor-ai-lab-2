"""Support service helpers."""

import pytest

from app.errors import ApiError
from app.support.service import sanitize_text


def test_sanitize_text_ok(app):
    with app.app_context():
        assert "hello" in sanitize_text("  hello  ", max_length=100).lower()


def test_sanitize_text_empty(app):
    with app.app_context():
        with pytest.raises(ApiError):
            sanitize_text("   ", max_length=100)

import pytest

from app.auth.permissions import validate_custom_permissions


def test_validate_custom_permissions_accepts_known_values():
    assert validate_custom_permissions(["chat:send", "knowledge:read"]) == [
        "chat:send",
        "knowledge:read",
    ]


def test_validate_custom_permissions_rejects_unknown_values():
    with pytest.raises(ValueError, match="未知权限"):
        validate_custom_permissions(["chat:send", "not:a:permission"])


def test_validate_custom_permissions_deduplicates():
    assert validate_custom_permissions(["chat:send", "chat:send"]) == ["chat:send"]

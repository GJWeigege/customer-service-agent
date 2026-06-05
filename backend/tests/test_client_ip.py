import pytest

from app.core.rate_limit import resolve_client_ip


def test_resolve_client_ip_ignores_forwarded_without_trusted_proxy():
    assert resolve_client_ip("203.0.113.10", "1.2.3.4", None, frozenset()) == "203.0.113.10"


def test_resolve_client_ip_uses_forwarded_from_trusted_proxy():
    trusted = frozenset({"127.0.0.1"})
    assert resolve_client_ip("127.0.0.1", "198.51.100.20, 10.0.0.1", None, trusted) == "198.51.100.20"


def test_resolve_client_ip_falls_back_to_real_ip():
    trusted = frozenset({"10.0.0.2"})
    assert resolve_client_ip("10.0.0.2", None, "198.51.100.33", trusted) == "198.51.100.33"

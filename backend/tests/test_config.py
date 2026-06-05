import pytest

from app.core.config import Settings


def test_validate_cors_origins_allows_empty_in_dev():
    settings = Settings(app_env="dev", cors_origins="")
    settings.validate_cors_origins_for_env()


def test_validate_cors_origins_rejects_empty_in_production():
    settings = Settings(app_env="production", cors_origins="")
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        settings.validate_cors_origins_for_env()


def test_validate_cors_origins_rejects_empty_in_staging():
    settings = Settings(app_env="staging", cors_origins="")
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        settings.validate_cors_origins_for_env()


def test_is_deployed_env():
    assert Settings(app_env="production").is_deployed_env() is True
    assert Settings(app_env="staging").is_deployed_env() is True
    assert Settings(app_env="dev").is_deployed_env() is False


def test_trusted_proxy_set_splits_and_trims():
    settings = Settings(trusted_proxies=" 127.0.0.1 ,10.0.0.1,")
    assert settings.trusted_proxy_set() == frozenset({"127.0.0.1", "10.0.0.1"})


def test_validate_auth_secret_rejects_default_in_production():
    settings = Settings(app_env="production", auth_secret_key="replace_this_for_production")
    with pytest.raises(ValueError, match="AUTH_SECRET_KEY"):
        settings.validate_auth_secret_for_env()


def test_validate_auth_secret_rejects_short_key_in_production():
    settings = Settings(app_env="production", auth_secret_key="short-key")
    with pytest.raises(ValueError, match="32"):
        settings.validate_auth_secret_for_env()


def test_cors_origin_list_splits_and_trims():
    settings = Settings(cors_origins=" http://a.test ,http://b.test, ")
    assert settings.cors_origin_list() == ["http://a.test", "http://b.test"]

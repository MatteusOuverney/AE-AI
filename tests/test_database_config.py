from pathlib import Path

import pytest

from ae_ai.database.config import DatabaseConfigurationError, DatabaseSettings
from ae_ai.database.session import create_database_engine


@pytest.fixture(autouse=True)
def clear_database_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ("MYSQL_HOST", "MYSQL_PORT", "MYSQL_DATABASE", "MYSQL_USER", "MYSQL_PASSWORD"):
        monkeypatch.delenv(key, raising=False)


def test_settings_from_file_and_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = tmp_path / ".env"
    password = "example:@/+#${literal}"
    env_file.write_text(f"MYSQL_PASSWORD='{password}'\nMYSQL_PORT=3307\n", encoding="utf-8")
    monkeypatch.setenv("MYSQL_PORT", "3310")

    settings = DatabaseSettings.from_env(env_file)
    assert settings.host == "127.0.0.1"
    assert settings.port == 3310
    assert settings.database == "ae_ai"
    assert settings.user == "ae_ai_app"
    assert settings.url.drivername == "mysql+pymysql"
    assert settings.url.password == password
    assert settings.url.query["charset"] == "utf8mb4"
    assert password not in repr(settings)
    assert password not in str(settings.url)


def test_settings_require_application_password(tmp_path: Path) -> None:
    with pytest.raises(DatabaseConfigurationError, match="MYSQL_PASSWORD"):
        DatabaseSettings.from_env(tmp_path / ".env")


@pytest.mark.parametrize("value", ["invalid", "0", "65536"])
def test_settings_reject_invalid_port(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("MYSQL_PASSWORD", "test-password")
    monkeypatch.setenv("MYSQL_PORT", value)
    with pytest.raises(DatabaseConfigurationError, match="MYSQL_PORT"):
        DatabaseSettings.from_env(tmp_path / ".env")


def test_settings_reject_root_user(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MYSQL_PASSWORD", "test-password")
    monkeypatch.setenv("MYSQL_USER", "root")
    with pytest.raises(DatabaseConfigurationError, match="MYSQL_USER"):
        DatabaseSettings.from_env(tmp_path / ".env")


def test_engine_uses_mysql_dialect_without_opening_connection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MYSQL_PASSWORD", "test-password")
    settings = DatabaseSettings.from_env(tmp_path / ".env")
    engine = create_database_engine(settings)
    try:
        assert engine.dialect.name == "mysql"
        assert engine.dialect.driver == "pymysql"
        assert engine.hide_parameters
    finally:
        engine.dispose()

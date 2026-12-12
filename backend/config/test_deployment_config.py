from pathlib import Path
from runpy import run_path

import pytest


def test_deployment_settings_can_use_configured_hosts_origins_and_database(monkeypatch, tmp_path):
    database = tmp_path / "persisted.sqlite3"
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "api.example.test, internal.example.test")
    monkeypatch.setenv("DJANGO_CORS_ALLOWED_ORIGINS", "https://www.example.test, https://preview.example.test")
    monkeypatch.setenv("DJANGO_DB_PATH", str(database))

    settings = run_path(str(Path(__file__).with_name("settings.py")))

    assert settings["ALLOWED_HOSTS"] == ["api.example.test", "internal.example.test"]
    assert settings["CORS_ALLOWED_ORIGINS"] == ["https://www.example.test", "https://preview.example.test"]
    assert Path(settings["DATABASES"]["default"]["NAME"]) == database


def test_production_uses_tls_postgresql(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://example:example@db.example.test/app?sslmode=verify-full")
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "api.example.test")
    monkeypatch.setenv("DEBUG", "True")
    settings = run_path(str(Path(__file__).with_name("production.py")))

    database = settings["DATABASES"]["default"]
    assert database["ENGINE"] == "django.db.backends.postgresql"
    assert database["HOST"] == "db.example.test"
    assert database["OPTIONS"]["sslmode"] == "verify-full"
    assert settings["DEBUG"] is False
    assert settings["SECURE_SSL_REDIRECT"] is True


def test_production_requires_an_explicit_database(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValueError, match="DATABASE_URL"):
        run_path(str(Path(__file__).with_name("production.py")))

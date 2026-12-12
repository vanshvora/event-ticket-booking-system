from pathlib import Path
from runpy import run_path


def test_deployment_settings_can_use_configured_hosts_origins_and_database(monkeypatch, tmp_path):
    database = tmp_path / "persisted.sqlite3"
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "api.example.test, internal.example.test")
    monkeypatch.setenv("DJANGO_CORS_ALLOWED_ORIGINS", "https://www.example.test, https://preview.example.test")
    monkeypatch.setenv("DJANGO_DB_PATH", str(database))

    settings = run_path(str(Path(__file__).with_name("settings.py")))

    assert settings["ALLOWED_HOSTS"] == ["api.example.test", "internal.example.test"]
    assert settings["CORS_ALLOWED_ORIGINS"] == ["https://www.example.test", "https://preview.example.test"]
    assert Path(settings["DATABASES"]["default"]["NAME"]) == database

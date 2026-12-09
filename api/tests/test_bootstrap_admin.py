from types import SimpleNamespace

from app import bootstrap_admin
from app.security import verify_password


class FakeSession:
    def __init__(self):
        self.added_user = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def scalar(self, _query):
        return None

    def add(self, user):
        self.added_user = user

    def commit(self):
        pass


def test_development_bootstrap_accepts_eight_character_password(monkeypatch):
    settings = SimpleNamespace(
        app_env="development",
        bootstrap_admin_username="admin",
        bootstrap_admin_password="Pass@123",
    )
    db = FakeSession()
    monkeypatch.setattr(bootstrap_admin, "get_settings", lambda: settings)
    monkeypatch.setattr(bootstrap_admin.command, "upgrade", lambda *_args: None)
    monkeypatch.setattr(bootstrap_admin, "SessionLocal", lambda: db)

    assert bootstrap_admin.main() == 0
    assert db.added_user.username == "admin"
    assert verify_password(settings.bootstrap_admin_password, db.added_user.password_hash)


def test_non_development_bootstrap_still_requires_twelve_characters(
    monkeypatch, capsys
):
    settings = SimpleNamespace(
        app_env="production",
        bootstrap_admin_username="admin",
        bootstrap_admin_password="Pass@123",
    )
    monkeypatch.setattr(bootstrap_admin, "get_settings", lambda: settings)

    assert bootstrap_admin.main() == 2
    assert "at least 12 characters" in capsys.readouterr().err

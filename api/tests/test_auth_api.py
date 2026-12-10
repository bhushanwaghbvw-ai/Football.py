from sqlalchemy import select

from app.models import Role, User
from app.security import hash_password


def create_account(
    database,
    username: str,
    role: Role,
    password: str = "SecurePassword!123",
    is_active: bool = True,
) -> User:
    with database.session_factory() as db:
        user = User(
            username=username,
            password_hash=hash_password(password),
            role=role,
            is_active=is_active,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def access_token(client, username: str, password: str = "SecurePassword!123") -> str:
    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def test_health_and_public_status_are_available_without_sign_in(client):
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").json() == {"status": "ready"}
    assert client.get("/api/public/status").json() == {"status": "ok", "read_only": True}


def test_login_rejects_bad_password_and_deactivated_account(client, test_database):
    create_account(test_database, "ref1", Role.REFEREE)
    create_account(test_database, "inactive", Role.REFEREE, is_active=False)

    wrong_password = client.post(
        "/api/auth/login",
        json={"username": "ref1", "password": "WrongPassword!123"},
    )
    deactivated = client.post(
        "/api/auth/login",
        json={"username": "inactive", "password": "SecurePassword!123"},
    )

    assert wrong_password.status_code == 401
    assert wrong_password.json()["detail"] == "Invalid username or password."
    assert deactivated.status_code == 401


def test_public_registration_creates_viewer_and_allows_mobile_sign_in(client, test_database):
    registration = client.post(
        "/api/auth/register",
        json={
            "full_name": "  Alex Example  ",
            "mobile_number": "+91 (98765) 43210",
            "password": "A-strong-password-123",
        },
    )

    assert registration.status_code == 201
    assert registration.json()["full_name"] == "Alex Example"
    assert registration.json()["mobile_number"] == "+919876543210"
    assert registration.json()["username"] == "+919876543210"
    assert registration.json()["role"] == "viewer"

    with test_database.session_factory() as db:
        user = db.scalar(select(User).where(User.mobile_number == "+919876543210"))
        assert user is not None
        assert user.password_hash != "A-strong-password-123"

    login = client.post(
        "/api/auth/login",
        json={
            "username": "+91 (98765) 43210",
            "password": "A-strong-password-123",
        },
    )
    assert login.status_code == 200


def test_public_registration_rejects_duplicate_mobile_and_role_assignment(client):
    payload = {
        "full_name": "Alex Example",
        "mobile_number": "9876543210",
        "password": "A-strong-password-123",
    }
    assert client.post("/api/auth/register", json=payload).status_code == 201
    duplicate = client.post("/api/auth/register", json=payload)
    attempted_privilege = client.post(
        "/api/auth/register",
        json={**payload, "mobile_number": "9876543211", "role": "administrator"},
    )

    assert duplicate.status_code == 409
    assert attempted_privilege.status_code == 422


def test_public_registration_validates_mobile_and_password(client):
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alex Example",
            "mobile_number": "123",
            "password": "short",
        },
    )

    assert response.status_code == 422


def test_only_administrator_can_list_or_manage_accounts(client, test_database):
    create_account(test_database, "admin1", Role.ADMINISTRATOR)
    create_account(test_database, "ref1", Role.REFEREE)
    create_account(test_database, "view1", Role.VIEWER)

    assert client.get("/api/admin/users").status_code == 401

    referee_headers = {"Authorization": f"Bearer {access_token(client, 'ref1')}"}
    viewer_headers = {"Authorization": f"Bearer {access_token(client, 'view1')}"}
    admin_headers = {"Authorization": f"Bearer {access_token(client, 'admin1')}"}

    assert client.get("/api/admin/users", headers=referee_headers).status_code == 403
    assert client.get("/api/admin/users", headers=viewer_headers).status_code == 403
    denied_create = client.post(
        "/api/admin/users",
        headers=viewer_headers,
        json={
            "username": "not-allowed",
            "password": "A-different-Password-123",
            "role": "referee",
        },
    )
    assert denied_create.status_code == 403

    created = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={
            "username": "New.Referee",
            "password": "A-different-Password-123",
            "role": "referee",
        },
    )
    assert created.status_code == 201
    assert created.json()["username"] == "new.referee"
    assert "password_hash" not in created.json()

    saved_user = test_database.session_factory
    with saved_user() as db:
        user = db.scalar(select(User).where(User.username == "new.referee"))
        assert user is not None
        assert user.password_hash != "A-different-Password-123"


def test_admin_can_change_roles_and_deactivate_user(client, test_database):
    create_account(test_database, "admin1", Role.ADMINISTRATOR)
    create_account(test_database, "ref1", Role.REFEREE)
    admin_headers = {"Authorization": f"Bearer {access_token(client, 'admin1')}"}
    referee_token = access_token(client, "ref1")

    accounts = client.get("/api/admin/users", headers=admin_headers).json()
    referee = next(account for account in accounts if account["username"] == "ref1")

    null_role = client.patch(
        f"/api/admin/users/{referee['id']}",
        headers=admin_headers,
        json={"role": None},
    )
    assert null_role.status_code == 422

    updated = client.patch(
        f"/api/admin/users/{referee['id']}",
        headers=admin_headers,
        json={"role": "viewer", "is_active": False},
    )
    assert updated.status_code == 200
    assert updated.json()["role"] == "viewer"
    assert updated.json()["is_active"] is False

    login_after_deactivation = client.post(
        "/api/auth/login",
        json={"username": "ref1", "password": "SecurePassword!123"},
    )
    assert login_after_deactivation.status_code == 401
    assert client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {referee_token}"},
    ).status_code == 401


def test_admin_cannot_remove_own_access(client, test_database):
    admin = create_account(test_database, "admin1", Role.ADMINISTRATOR)
    headers = {"Authorization": f"Bearer {access_token(client, admin.username)}"}

    own_deactivation = client.patch(
        f"/api/admin/users/{admin.id}",
        headers=headers,
        json={"is_active": False},
    )
    assert own_deactivation.status_code == 400

def test_expired_or_invalid_token_is_rejected(client):
    response = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer not-a-valid-token"},
    )
    assert response.status_code == 401

from sqlalchemy import select

from app.models import AuditRecord, Branch, Ground, Role, Team, User
from app.security import hash_password


def create_account(database, username: str, role: Role) -> None:
    with database.session_factory() as db:
        db.add(
            User(
                username=username,
                password_hash=hash_password("SecurePassword!123"),
                role=role,
                is_active=True,
            )
        )
        db.commit()


def auth_header(client, username: str = "admin1") -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": "SecurePassword!123"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_branch(client, headers: dict[str, str], name: str) -> dict:
    response = client.post(
        "/api/admin/branches",
        headers=headers,
        json={"name": name},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_admin_manages_branches_and_public_list_excludes_inactive(client, test_database):
    create_account(test_database, "admin1", Role.ADMINISTRATOR)
    headers = auth_header(client)
    north = create_branch(client, headers, "North")

    duplicate = client.post(
        "/api/admin/branches",
        headers=headers,
        json={"name": " north "},
    )
    assert duplicate.status_code == 409
    assert [branch["name"] for branch in client.get("/api/branches").json()] == ["North"]

    renamed = client.patch(
        f"/api/admin/branches/{north['id']}",
        headers=headers,
        json={"name": "Northern"},
    )
    assert renamed.status_code == 200
    deactivated = client.patch(
        f"/api/admin/branches/{north['id']}",
        headers=headers,
        json={"is_active": False},
    )
    assert deactivated.status_code == 200
    assert client.get("/api/branches").json() == []
    assert client.get(
        "/api/admin/branches?include_inactive=true",
        headers=headers,
    ).json()[0]["is_active"] is False

    with test_database.session_factory() as db:
        audit = db.scalar(
            select(AuditRecord).where(
                AuditRecord.entity_type == "branch",
                AuditRecord.entity_id == north["id"],
                AuditRecord.operation == "updated",
            )
        )
        assert audit is not None
        assert audit.before_values == {"name": "North"}
        assert audit.after_values == {"name": "Northern"}


def test_team_and_ground_names_are_unique_within_each_branch(client, test_database):
    create_account(test_database, "admin1", Role.ADMINISTRATOR)
    headers = auth_header(client)
    north = create_branch(client, headers, "North")
    south = create_branch(client, headers, "South")

    for endpoint, label in (("/api/admin/teams", "Falcons"), ("/api/admin/grounds", "Field")):
        north_record = client.post(
            endpoint,
            headers=headers,
            json={"branch_id": north["id"], "name": label},
        )
        south_record = client.post(
            endpoint,
            headers=headers,
            json={"branch_id": south["id"], "name": label},
        )
        duplicate = client.post(
            endpoint,
            headers=headers,
            json={"branch_id": north["id"], "name": label.upper()},
        )

        assert north_record.status_code == 201, north_record.text
        assert south_record.status_code == 201, south_record.text
        assert north_record.json()["branch_name"] == "North"
        assert south_record.json()["branch_id"] == south["id"]
        assert duplicate.status_code == 409


def test_admin_can_assign_legacy_team_and_ground_to_a_branch(client, test_database):
    create_account(test_database, "admin1", Role.ADMINISTRATOR)
    headers = auth_header(client)
    branch = create_branch(client, headers, "West")
    with test_database.session_factory() as db:
        ground = Ground(name="Legacy Ground")
        team = Team(name="Legacy Team")
        db.add_all([ground, team])
        db.commit()
        ground_id, team_id = ground.id, team.id

    ground_update = client.patch(
        f"/api/admin/grounds/{ground_id}",
        headers=headers,
        json={"branch_id": branch["id"]},
    )
    team_update = client.patch(
        f"/api/admin/teams/{team_id}",
        headers=headers,
        json={"branch_id": branch["id"]},
    )

    assert ground_update.status_code == 200, ground_update.text
    assert team_update.status_code == 200, team_update.text
    assert ground_update.json()["branch_name"] == "West"
    assert team_update.json()["branch_name"] == "West"


def test_non_administrators_cannot_manage_branches(client, test_database):
    create_account(test_database, "ref1", Role.REFEREE)
    headers = auth_header(client, "ref1")

    assert client.get("/api/admin/branches", headers=headers).status_code == 403
    assert client.post(
        "/api/admin/branches",
        headers=headers,
        json={"name": "No access"},
    ).status_code == 403


def test_inactive_branch_cannot_supply_new_scheduling_choices(client, test_database):
    create_account(test_database, "admin1", Role.ADMINISTRATOR)
    headers = auth_header(client)
    branch = create_branch(client, headers, "East")
    team = client.post(
        "/api/admin/teams",
        headers=headers,
        json={"branch_id": branch["id"], "name": "Owls"},
    )
    ground = client.post(
        "/api/admin/grounds",
        headers=headers,
        json={"branch_id": branch["id"], "name": "East Field"},
    )
    assert team.status_code == 201
    assert ground.status_code == 201

    deactivated = client.patch(
        f"/api/admin/branches/{branch['id']}",
        headers=headers,
        json={"is_active": False},
    )
    assert deactivated.status_code == 200
    assert client.get("/api/admin/teams/lookup", headers=headers).json() == []
    assert client.get("/api/admin/grounds/lookup", headers=headers).json() == []
    assert client.post(
        "/api/admin/teams",
        headers=headers,
        json={"branch_id": branch["id"], "name": "New Owls"},
    ).status_code == 422

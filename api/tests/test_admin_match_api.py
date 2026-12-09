from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models import AuditRecord, Branch, Ground, Match, Role, Team, User
from app.security import hash_password


def create_account(database, username: str, role: Role) -> User:
    with database.session_factory() as db:
        user = User(
            username=username,
            password_hash=hash_password("SecurePassword!123"),
            role=role,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def auth_header(client, username: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": "SecurePassword!123"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_fixtures(database):
    with database.session_factory() as db:
        branch = Branch(name="Test Branch")
        ground = Ground(name="North Ground", description="North side")
        home = Team(name="Falcons")
        away = Team(name="Tigers")
        db.add(branch)
        db.flush()
        ground.branch_id = branch.id
        home.branch_id = branch.id
        away.branch_id = branch.id
        referee = User(
            username="referee1",
            password_hash=hash_password("SecurePassword!123"),
            role=Role.REFEREE,
            is_active=True,
        )
        db.add_all([ground, home, away, referee])
        db.commit()
        return ground.id, home.id, away.id, referee.id


def create_match_payload(ground_id, home_id, away_id, referee_id, start=None):
    return {
        "home_team_id": home_id,
        "away_team_id": away_id,
        "ground_id": ground_id,
        "referee_user_id": referee_id,
        "scheduled_start_at": (start or datetime(2026, 12, 6, 9, tzinfo=timezone.utc)).isoformat(),
        "scheduled_duration_minutes": 120,
    }


def test_admin_manages_grounds_and_teams_with_case_insensitive_uniqueness(client, test_database):
    create_account(test_database, "admin1", Role.ADMINISTRATOR)
    headers = auth_header(client, "admin1")
    branch = client.post(
        "/api/admin/branches",
        headers=headers,
        json={"name": "North Branch"},
    ).json()

    ground = client.post(
        "/api/admin/grounds",
        headers=headers,
        json={
            "branch_id": branch["id"],
            "name": "  North Ground ",
            "description": "Field 1",
        },
    )
    team = client.post(
        "/api/admin/teams",
        headers=headers,
        json={
            "branch_id": branch["id"],
            "name": "Falcons",
            "organization": "Local League",
        },
    )
    assert ground.status_code == 201
    assert ground.json()["name"] == "North Ground"
    assert team.status_code == 201

    duplicate_ground = client.post(
        "/api/admin/grounds",
        headers=headers,
        json={"branch_id": branch["id"], "name": "north ground"},
    )
    duplicate_team = client.post(
        "/api/admin/teams",
        headers=headers,
        json={"branch_id": branch["id"], "name": "FALCONS"},
    )
    assert duplicate_ground.status_code == 409
    assert duplicate_team.status_code == 409

    inactive_ground = client.patch(
        f"/api/admin/grounds/{ground.json()['id']}",
        headers=headers,
        json={"is_active": False},
    )
    inactive_team = client.patch(
        f"/api/admin/teams/{team.json()['id']}",
        headers=headers,
        json={"is_active": False},
    )
    assert inactive_ground.status_code == 200
    assert inactive_team.status_code == 200
    assert len(client.get("/api/admin/grounds", headers=headers).json()) == 0
    assert len(
        client.get("/api/admin/grounds?include_inactive=true", headers=headers).json()
    ) == 1


def test_referees_and_viewers_cannot_manage_grounds_or_teams(client, test_database):
    create_account(test_database, "admin1", Role.ADMINISTRATOR)
    create_account(test_database, "ref1", Role.REFEREE)
    create_account(test_database, "viewer1", Role.VIEWER)

    for username in ("ref1", "viewer1"):
        headers = auth_header(client, username)
        assert client.get("/api/admin/grounds", headers=headers).status_code == 403
        denied = client.post(
            "/api/admin/teams",
            headers=headers,
            json={"name": f"{username}-team"},
        )
        assert denied.status_code == 403


def test_admin_schedules_match_and_prevents_overlapping_ground_booking(
    client, test_database
):
    create_account(test_database, "admin1", Role.ADMINISTRATOR)
    ground_id, home_id, away_id, referee_id = create_fixtures(test_database)
    headers = auth_header(client, "admin1")

    created = client.post(
        "/api/admin/matches",
        headers=headers,
        json=create_match_payload(ground_id, home_id, away_id, referee_id),
    )
    assert created.status_code == 201, created.text
    match = created.json()
    assert match["status"] == "scheduled"
    assert match["home_score"] == match["away_score"] == 0
    assert match["scheduled_start_at"].endswith("Z")
    assert match["ground_name"] == "North Ground"

    conflict_start = datetime(2026, 12, 6, 10, 30, tzinfo=timezone.utc)
    conflict = client.post(
        "/api/admin/matches",
        headers=headers,
        json=create_match_payload(ground_id, home_id, away_id, referee_id, conflict_start),
    )
    assert conflict.status_code == 409
    assert "overlapping" in conflict.json()["detail"]

    override_payload = create_match_payload(
        ground_id, home_id, away_id, referee_id, conflict_start
    )
    override_payload.update(
        {"override_conflict": True, "override_reason": "Ground operations confirmed."}
    )
    overridden = client.post(
        "/api/admin/matches",
        headers=headers,
        json=override_payload,
    )
    assert overridden.status_code == 201, overridden.text

    with test_database.session_factory() as db:
        override_audit = db.scalar(
            select(AuditRecord).where(
                AuditRecord.entity_id == overridden.json()["id"],
                AuditRecord.operation == "schedule_conflict_overridden",
            )
        )
        assert override_audit is not None
        assert override_audit.reason == "Ground operations confirmed."


def test_match_validation_and_edit_are_audited(client, test_database):
    create_account(test_database, "admin1", Role.ADMINISTRATOR)
    ground_id, home_id, away_id, referee_id = create_fixtures(test_database)
    headers = auth_header(client, "admin1")
    payload = create_match_payload(ground_id, home_id, away_id, referee_id)

    same_team = dict(payload, away_team_id=home_id)
    assert client.post("/api/admin/matches", headers=headers, json=same_team).status_code == 422

    scheduled = client.post("/api/admin/matches", headers=headers, json=payload)
    assert scheduled.status_code == 201, scheduled.text
    match_id = scheduled.json()["id"]

    moved_start = datetime(2026, 12, 6, 15, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    updated = client.patch(
        f"/api/admin/matches/{match_id}",
        headers=headers,
        json={"scheduled_start_at": moved_start.isoformat()},
    )
    assert updated.status_code == 200
    assert updated.json()["scheduled_start_at"] == "2026-12-06T09:30:00Z"

    with test_database.session_factory() as db:
        saved = db.get(Match, match_id)
        audit = db.scalar(
            select(AuditRecord).where(
                AuditRecord.entity_type == "match",
                AuditRecord.entity_id == match_id,
                AuditRecord.operation == "updated",
            )
        )
        assert saved is not None
        assert saved.scheduled_start_at == datetime(2026, 12, 6, 9, 30, tzinfo=timezone.utc)
        assert audit is not None
        assert audit.before_values["scheduled_start_at"] == payload["scheduled_start_at"]


def test_public_match_search_and_detail_are_read_only(client, test_database):
    create_account(test_database, "admin1", Role.ADMINISTRATOR)
    ground_id, home_id, away_id, referee_id = create_fixtures(test_database)
    headers = auth_header(client, "admin1")
    match_response = client.post(
        "/api/admin/matches",
        headers=headers,
        json=create_match_payload(ground_id, home_id, away_id, referee_id),
    )
    match_id = match_response.json()["id"]

    listing = client.get("/api/matches?team=fALC")
    detail = client.get(f"/api/matches/{match_id}")
    assert listing.status_code == 200
    assert [item["id"] for item in listing.json()] == [match_id]
    assert detail.json()["home_team_name"] == "Falcons"
    assert client.post("/api/matches", json={}).status_code == 405
    assert client.patch(f"/api/matches/{match_id}", json={}).status_code == 405

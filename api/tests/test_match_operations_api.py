from datetime import datetime, timezone

from app.models import AuditRecord, Branch, Match, MatchEvent, MatchStatus, Role, User
from app.security import hash_password


def create_account(database, username: str, role: Role):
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


def auth_header(client, username: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": "SecurePassword!123"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def schedule_match(client, admin_headers: dict[str, str], fixture_ids):
    ground_id, home_id, away_id, referee_id = fixture_ids
    response = client.post(
        "/api/admin/matches",
        headers=admin_headers,
        json={
            "home_team_id": home_id,
            "away_team_id": away_id,
            "ground_id": ground_id,
            "referee_user_id": referee_id,
            "scheduled_start_at": datetime(2026, 12, 6, 9, tzinfo=timezone.utc).isoformat(),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_fixtures(database):
    from app.models import Ground, Team, User

    with database.session_factory() as db:
        branch = Branch(name="Test Branch")
        db.add(branch)
        db.flush()
        ground = Ground(name="North Ground", branch_id=branch.id)
        home = Team(name="Falcons", branch_id=branch.id)
        away = Team(name="Tigers", branch_id=branch.id)
        referee = User(
            username="assigned-referee",
            password_hash=hash_password("SecurePassword!123"),
            role=Role.REFEREE,
            is_active=True,
        )
        db.add_all([ground, home, away, referee])
        db.commit()
        return ground.id, home.id, away.id, referee.id


def test_assigned_referee_transitions_match_and_records_goal(client, test_database):
    create_account(test_database, "admin1", Role.ADMINISTRATOR)
    fixture_ids = create_fixtures(test_database)
    admin_headers = auth_header(client, "admin1")
    referee_headers = auth_header(client, "assigned-referee")
    match = schedule_match(client, admin_headers, fixture_ids)

    not_live = client.post(
        f"/api/matches/{match['id']}/events",
        headers=referee_headers,
        json={"team_id": fixture_ids[1]},
    )
    assert not_live.status_code == 409

    started = client.post(
        f"/api/matches/{match['id']}/status",
        headers=referee_headers,
        json={"status": "live"},
    )
    assert started.status_code == 200
    assert started.json()["status"] == "live"

    goal = client.post(
        f"/api/matches/{match['id']}/events",
        headers=referee_headers,
        json={"team_id": fixture_ids[1], "minute": 7, "period": "First half"},
    )
    assert goal.status_code == 201
    assert (goal.json()["home_score"], goal.json()["away_score"]) == (1, 0)
    assert goal.json()["events"][0]["actor_username"] == "assigned-referee"

    paused = client.post(
        f"/api/matches/{match['id']}/status",
        headers=referee_headers,
        json={"status": "paused"},
    )
    assert paused.status_code == 200
    invalid_resume = client.post(
        f"/api/matches/{match['id']}/status",
        headers=referee_headers,
        json={"status": "paused"},
    )
    assert invalid_resume.status_code == 409

    resumed = client.post(
        f"/api/matches/{match['id']}/status",
        headers=referee_headers,
        json={"status": "live"},
    )
    finished = client.post(
        f"/api/matches/{match['id']}/status",
        headers=referee_headers,
        json={"status": "completed"},
    )
    assert resumed.status_code == 200
    assert finished.status_code == 200
    assert finished.json()["status"] == "completed"
    assert finished.json()["home_score"] == 1


def test_only_assigned_referee_or_admin_can_operate_on_match(client, test_database):
    create_account(test_database, "admin1", Role.ADMINISTRATOR)
    create_account(test_database, "other-referee", Role.REFEREE)
    create_account(test_database, "viewer1", Role.VIEWER)
    fixture_ids = create_fixtures(test_database)
    admin_headers = auth_header(client, "admin1")
    match = schedule_match(client, admin_headers, fixture_ids)

    for username in ("other-referee", "viewer1"):
        headers = auth_header(client, username)
        denied = client.post(
            f"/api/matches/{match['id']}/status",
            headers=headers,
            json={"status": "live"},
        )
        assert denied.status_code == 403
        detail = client.get(
            f"/api/referee/matches/{match['id']}",
            headers=headers,
        )
        assert detail.status_code == (403 if username == "viewer1" else 404)

    admin_cancel = client.post(
        f"/api/matches/{match['id']}/status",
        headers=admin_headers,
        json={"status": "cancelled"},
    )
    assert admin_cancel.status_code == 200
    assert admin_cancel.json()["status"] == "cancelled"


def test_event_corrections_and_removals_recalculate_score_and_are_audited(
    client, test_database
):
    create_account(test_database, "admin1", Role.ADMINISTRATOR)
    create_account(test_database, "viewer1", Role.VIEWER)
    fixture_ids = create_fixtures(test_database)
    admin_headers = auth_header(client, "admin1")
    referee_headers = auth_header(client, "assigned-referee")
    match = schedule_match(client, admin_headers, fixture_ids)
    match_id = match["id"]
    client.post(
        f"/api/matches/{match_id}/status",
        headers=referee_headers,
        json={"status": "live"},
    )
    goal = client.post(
        f"/api/matches/{match_id}/events",
        headers=referee_headers,
        json={"team_id": fixture_ids[1], "minute": 7},
    )
    event_id = goal.json()["events"][0]["id"]

    corrected = client.post(
        f"/api/matches/{match_id}/events/{event_id}/correction",
        headers=referee_headers,
        json={
            "team_id": fixture_ids[2],
            "minute": 12,
            "reason": "The original team and minute were recorded incorrectly.",
        },
    )
    assert corrected.status_code == 200, corrected.text
    assert (corrected.json()["home_score"], corrected.json()["away_score"]) == (0, 1)
    assert corrected.json()["events"][0]["minute"] == 12

    admin_corrected = client.post(
        f"/api/matches/{match_id}/events/{event_id}/correction",
        headers=admin_headers,
        json={"minute": 13, "reason": "Administrator verified the match report."},
    )
    assert admin_corrected.status_code == 200, admin_corrected.text
    assert admin_corrected.json()["events"][0]["minute"] == 13

    removed = client.post(
        f"/api/matches/{match_id}/events/{event_id}/correction",
        headers=referee_headers,
        json={"remove": True, "reason": "The goal was disallowed."},
    )
    assert removed.status_code == 200
    assert (removed.json()["home_score"], removed.json()["away_score"]) == (0, 0)
    assert removed.json()["events"][0]["is_active"] is False

    missing_reason = client.post(
        f"/api/matches/{match_id}/events/{event_id}/correction",
        headers=referee_headers,
        json={"minute": 15},
    )
    assert missing_reason.status_code == 422

    history = client.get(f"/api/admin/matches/{match_id}/audit", headers=auth_header(client, "admin1"))
    assert history.status_code == 200
    assert client.get(
        f"/api/admin/matches/{match_id}/audit",
        headers=auth_header(client, "viewer1"),
    ).status_code == 403
    operations = [record["operation"] for record in history.json()]
    assert "status_changed" in operations
    assert "goal_recorded" in operations
    assert "event_corrected" in operations
    assert "event_removed" in operations
    removal = next(record for record in history.json() if record["operation"] == "event_removed")
    assert removal["actor_username"] == "assigned-referee"
    assert removal["reason"] == "The goal was disallowed."
    administrator_correction = next(
        record
        for record in history.json()
        if record["operation"] == "event_corrected"
        and record["actor_username"] == "admin1"
    )
    assert administrator_correction["reason"] == "Administrator verified the match report."

    with test_database.session_factory() as db:
        persisted_match = db.get(Match, match_id)
        persisted_event = db.get(MatchEvent, event_id)
        records = db.query(AuditRecord).filter(AuditRecord.entity_type == "match_event").all()
        assert persisted_match.status == MatchStatus.LIVE
        assert persisted_event.is_active is False
        assert len(records) == 4

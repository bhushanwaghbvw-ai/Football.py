from datetime import datetime, timezone

from app.models import AuditRecord, Role, Sport, User
from app.security import hash_password


def _account(database, username: str, role: Role) -> None:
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


def _auth(client, username: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": "SecurePassword!123"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _fixture_setup(client, sport: Sport):
    branch = client.post(
        "/api/admin/branches",
        headers=_auth(client, "admin"),
        json={"name": f"{sport.value} branch"},
    ).json()
    headers = _auth(client, "admin")
    ground = client.post(
        "/api/admin/grounds",
        headers=headers,
        json={"branch_id": branch["id"], "name": f"{sport.value} ground"},
    ).json()
    home = client.post(
        "/api/admin/teams",
        headers=headers,
        json={"branch_id": branch["id"], "name": f"{sport.value} home"},
    ).json()
    away = client.post(
        "/api/admin/teams",
        headers=headers,
        json={"branch_id": branch["id"], "name": f"{sport.value} away"},
    ).json()
    tournament = client.post(
        "/api/admin/tournaments",
        headers=headers,
        json={"name": f"{sport.value} tournament"},
    ).json()
    competition = client.post(
        f"/api/admin/tournaments/{tournament['id']}/competitions",
        headers=headers,
        json={"name": f"{sport.value} event", "sport": sport.value},
    ).json()
    for team in (home, away):
        response = client.post(
            f"/api/admin/competitions/{competition['id']}/teams",
            headers=headers,
            json={"team_id": team["id"]},
        )
        assert response.status_code == 201
    referee = client.get("/api/admin/referees/lookup", headers=headers).json()[0]
    match = client.post(
        "/api/admin/matches",
        headers=headers,
        json={
            "competition_id": competition["id"],
            "home_team_id": home["id"],
            "away_team_id": away["id"],
            "ground_id": ground["id"],
            "referee_user_id": referee["id"],
            "scheduled_start_at": datetime(2026, 12, 10, 10, tzinfo=timezone.utc).isoformat(),
            "scheduled_duration_minutes": 120,
        },
    )
    assert match.status_code == 201, match.text
    return headers, match.json(), competition


def test_admin_creates_tournament_and_competitions(client, test_database):
    _account(test_database, "admin", Role.ADMINISTRATOR)
    _account(test_database, "viewer", Role.VIEWER)
    headers = _auth(client, "admin")

    tournament = client.post(
        "/api/admin/tournaments",
        headers=headers,
        json={"name": "  AQM Cup  ", "description": "Annual event"},
    )
    assert tournament.status_code == 201
    assert tournament.json()["name"] == "AQM Cup"

    competitions = []
    for sport in ("football", "tennis", "chess", "cricket"):
        response = client.post(
            f"/api/admin/tournaments/{tournament.json()['id']}/competitions",
            headers=headers,
            json={"name": f"{sport.title()} event", "sport": sport},
        )
        assert response.status_code == 201
        competitions.append(response.json())

    public = client.get(f"/api/tournaments/{tournament.json()['id']}/competitions")
    assert public.status_code == 200
    assert {item["sport"] for item in public.json()} == {
        "football",
        "tennis",
        "chess",
        "cricket",
    }
    options = client.get("/api/dashboard/options").json()
    assert tournament.json()["id"] in {
        item["id"] for item in options["tournaments"]
    }
    assert {"football", "tennis", "chess", "cricket"}.issubset(options["sports"])
    audit = client.get(
        f"/api/admin/tournaments/{tournament.json()['id']}/audit",
        headers=headers,
    )
    assert audit.status_code == 200
    assert [item["entity_type"] for item in audit.json()].count("competition") == 4
    assert client.post(
        "/api/admin/tournaments",
        headers=_auth(client, "viewer"),
        json={"name": "Unauthorized"},
    ).status_code == 403


def test_sport_specific_results_are_validated_and_audited(client, test_database):
    _account(test_database, "admin", Role.ADMINISTRATOR)
    _account(test_database, "referee", Role.REFEREE)
    _account(test_database, "stranger", Role.REFEREE)
    admin_headers = _auth(client, "admin")
    referee_headers = _auth(client, "referee")
    stranger_headers = _auth(client, "stranger")

    cases = (
        (
            Sport.TENNIS,
            {
                "sport": "tennis",
                "sets": [
                    {"home_games": 6, "away_games": 4},
                    {"home_games": 7, "away_games": 6, "home_tiebreak_points": 7, "away_tiebreak_points": 5},
                ],
            },
        ),
        (Sport.CHESS, {"sport": "chess", "outcome": "draw"}),
        (
            Sport.CRICKET,
            {
                "sport": "cricket",
                "innings": [
                    {"team_id": 1, "runs": 150, "wickets": 7, "overs": 20, "balls": 0},
                    {"team_id": 2, "runs": 151, "wickets": 5, "overs": 19, "balls": 3},
                ],
                "outcome": "away_win",
            },
        ),
    )

    for sport, result in cases:
        _, match, competition = _fixture_setup(client, sport)
        if sport == Sport.CRICKET:
            enrolled = client.get(
                f"/api/admin/competitions/{competition['id']}/teams",
                headers=admin_headers,
            ).json()
            result["innings"][0]["team_id"] = enrolled[0]["team_id"]
            result["innings"][1]["team_id"] = enrolled[1]["team_id"]

        assert client.post(
            f"/api/matches/{match['id']}/status",
            headers=referee_headers,
            json={"status": "live"},
        ).status_code == 200
        assert client.post(
            f"/api/matches/{match['id']}/events",
            headers=referee_headers,
            json={"team_id": match["home_team_id"]},
        ).status_code == 422
        assert client.put(
            f"/api/matches/{match['id']}/result",
            headers=stranger_headers,
            json={"result": result},
        ).status_code == 403
        saved = client.put(
            f"/api/matches/{match['id']}/result",
            headers=referee_headers,
            json={"result": result},
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["result"]["sport"] == sport.value
        assert saved.json()["sport"] == sport.value
        filtered = client.get(f"/api/matches?sport={sport.value}")
        assert filtered.status_code == 200
        assert [item["id"] for item in filtered.json()] == [match["id"]]
        with test_database.session_factory() as db:
            audit = db.query(AuditRecord).filter_by(
                entity_type="match",
                entity_id=match["id"],
                operation="sport_result_recorded",
            ).one()
            assert audit.after_values["result"] == saved.json()["result"]

        wrong_result = {"sport": "chess", "outcome": "home_win"}
        rejected = client.put(
            f"/api/matches/{match['id']}/result",
            headers=referee_headers,
            json={"result": wrong_result},
        )
        if sport != Sport.CHESS:
            assert rejected.status_code == 422
        else:
            missing_reason = client.put(
                f"/api/matches/{match['id']}/result",
                headers=referee_headers,
                json={"result": result},
            )
            assert missing_reason.status_code == 422
            corrected = client.put(
                f"/api/matches/{match['id']}/result",
                headers=referee_headers,
                json={"result": wrong_result, "reason": "Corrected after review."},
            )
            assert corrected.status_code == 200
            assert client.post(
                f"/api/matches/{match['id']}/status",
                headers=referee_headers,
                json={"status": "completed"},
            ).status_code == 200
            completed_correction = client.put(
                f"/api/matches/{match['id']}/result",
                headers=referee_headers,
                json={"result": {"sport": "chess", "outcome": "away_win"}, "reason": "Final review."},
            )
            assert completed_correction.status_code == 200


def test_competition_fixture_requires_enrolled_teams(client, test_database):
    _account(test_database, "admin", Role.ADMINISTRATOR)
    headers = _auth(client, "admin")
    branch = client.post(
        "/api/admin/branches",
        headers=headers,
        json={"name": "North"},
    ).json()
    ground = client.post(
        "/api/admin/grounds",
        headers=headers,
        json={"branch_id": branch["id"], "name": "Main ground"},
    ).json()
    teams = [
        client.post(
            "/api/admin/teams",
            headers=headers,
            json={"branch_id": branch["id"], "name": name},
        ).json()
        for name in ("Home", "Away")
    ]
    tournament = client.post(
        "/api/admin/tournaments",
        headers=headers,
        json={"name": "Cup"},
    ).json()
    competition = client.post(
        f"/api/admin/tournaments/{tournament['id']}/competitions",
        headers=headers,
        json={"name": "Chess", "sport": "chess"},
    ).json()
    referee = client.post(
        "/api/admin/users",
        headers=headers,
        json={
            "username": "referee",
            "password": "SecurePassword!123",
            "role": "referee",
        },
    ).json()
    response = client.post(
        "/api/admin/matches",
        headers=headers,
        json={
            "competition_id": competition["id"],
            "home_team_id": teams[0]["id"],
            "away_team_id": teams[1]["id"],
            "ground_id": ground["id"],
            "referee_user_id": referee["id"],
            "scheduled_start_at": datetime(2026, 12, 10, 10, tzinfo=timezone.utc).isoformat(),
        },
    )
    assert response.status_code == 422
    assert "registered in the competition" in response.json()["detail"]

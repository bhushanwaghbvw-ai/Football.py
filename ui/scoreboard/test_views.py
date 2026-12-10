from unittest.mock import Mock, patch

from django.test import Client, SimpleTestCase
from django.urls import reverse
import requests


class PublicAndLoginViewTests(SimpleTestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)

    def mock_dashboard_get(self, mock_get, matches):
        score_response = Mock(status_code=200)
        score_response.json.return_value = matches
        options_response = Mock(status_code=200)
        options_response.json.return_value = {
            "branches": [],
            "grounds": [],
            "tournaments": [],
            "sports": ["football", "tennis", "chess", "cricket"],
            "statuses": ["scheduled", "live", "paused", "completed", "cancelled"],
        }
        mock_get.side_effect = [score_response, options_response]

    @patch("scoreboard.views.requests.get")
    def test_home_is_public_and_shows_current_match_scores(self, mock_get):
        match = {
            "id": 1,
            "home_team_name": "Tigers",
            "home_score": 2,
            "away_team_name": "Lions",
            "away_score": 1,
            "ground_name": "Main Ground",
            "scheduled_start_at": "2026-12-10T10:00:00Z",
            "status": "live",
        }
        self.mock_dashboard_get(mock_get, [match])

        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "AQM Tournament Scoreboard")
        self.assertContains(response, "Tigers")
        self.assertContains(response, "Tigers vs Lions")
        self.assertContains(response, "2 - 1")
        self.assertContains(response, "Lions")
        self.assertContains(response, "Main Ground")
        self.assertContains(response, "LIVE")
        self.assertContains(response, "setInterval(refreshScores, 5000)")
        self.assertContains(response, "Scheduled")
        self.assertContains(response, "Tournament")
        self.assertContains(response, "All sports")

    @patch("scoreboard.views.requests.get")
    def test_home_reports_when_scores_are_unavailable(self, mock_get):
        mock_get.side_effect = requests.ConnectionError("API unavailable")

        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Live scores are temporarily unavailable.")
        self.assertContains(response, "The score service is unavailable. Please try again.")

    @patch("scoreboard.views.requests.get")
    def test_public_score_refresh_returns_match_data(self, mock_get):
        match = {"id": 1, "home_score": 1, "away_score": 0}
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = [match]

        response = self.client.get(reverse("public_match_scores"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"matches": [{**match, "result_display": "1 - 0"}]},
        )

    @patch("scoreboard.views.requests.get")
    def test_public_score_refresh_reports_api_failure(self, mock_get):
        mock_get.side_effect = requests.ConnectionError("API unavailable")

        response = self.client.get(reverse("public_match_scores"))

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json(),
            {"detail": "The score service is unavailable. Please try again."},
        )

    @patch("scoreboard.views.requests.get")
    def test_home_shows_empty_state_when_no_matches_exist(self, mock_get):
        self.mock_dashboard_get(mock_get, [])

        response = self.client.get(reverse("home"))

        self.assertContains(response, "No fixtures match these filters.")

    @patch("scoreboard.views.requests.get")
    def test_dashboard_applies_combined_filters_to_api(self, mock_get):
        self.mock_dashboard_get(mock_get, [])
        response = self.client.get(
            reverse("home"),
            {
                "tournament_id": "4",
                "sport": "chess",
                "branch_id": "2",
                "ground_id": "6",
                "status": "live",
                "team": "Falcons",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            mock_get.call_args_list[0].kwargs["params"],
            {
                "tournament_id": "4",
                "sport": "chess",
                "branch_id": "2",
                "ground_id": "6",
                "status": "live",
                "team": "Falcons",
            },
        )
        self.assertContains(response, "value=\"Falcons\"")

    @patch("scoreboard.views.requests.get")
    def test_fixture_detail_formats_sport_result_and_history(self, mock_get):
        fixture = {
            "id": 7,
            "home_team_id": 11,
            "home_team_name": "Tigers",
            "away_team_id": 12,
            "away_team_name": "Lions",
            "ground_name": "Main Ground",
            "branch_name": "North",
            "tournament_name": "AQM Cup",
            "sport": "cricket",
            "scheduled_start_at": "2026-12-10T10:00:00Z",
            "status": "completed",
            "result": {
                "sport": "cricket",
                "innings": [
                    {"team_id": 11, "runs": 150, "wickets": 7, "overs": 20, "balls": 0},
                    {"team_id": 12, "runs": 151, "wickets": 5, "overs": 19, "balls": 3},
                ],
                "outcome": "away_win",
            },
            "events": [],
        }
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = fixture

        response = self.client.get(reverse("fixture_detail", args=[7]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Tigers: 150/7 (20.0 ov)")
        self.assertContains(response, "Lions: 151/5 (19.3 ov)")
        self.assertContains(response, "AQM Cup")

    @patch("scoreboard.views.requests.get")
    def test_public_fixture_data_returns_current_result(self, mock_get):
        fixture = {
            "id": 7,
            "home_team_id": 11,
            "home_team_name": "Tigers",
            "away_team_id": 12,
            "away_team_name": "Lions",
            "home_score": 0,
            "away_score": 0,
            "sport": "chess",
            "result": {"sport": "chess", "outcome": "home_win"},
        }
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = fixture

        response = self.client.get(reverse("public_fixture_data", args=[7]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["fixture"]["result_display"], "Tigers won")

    def test_ui_health_check(self):
        response = self.client.get(reverse("health"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    @patch("scoreboard.views.requests.get")
    @patch("scoreboard.views.requests.post")
    def test_successful_login_opens_admin_account_page(self, mock_post, mock_get):
        mock_post.return_value = Mock(status_code=200)
        mock_post.return_value.json.return_value = {"access_token": "signed-api-token"}
        current_user_response = Mock(status_code=200)
        current_user_response.json.return_value = {
            "id": 1,
            "username": "admin1",
            "role": "administrator",
        }
        account_list_response = Mock(status_code=200)
        account_list_response.json.return_value = [
            {"id": 1, "username": "admin1", "role": "administrator", "is_active": True}
        ]
        mock_get.side_effect = [current_user_response, account_list_response]

        login_page = self.client.get(reverse("login"))
        csrf_token = login_page.cookies["csrftoken"].value
        response = self.client.post(
            reverse("login"),
            {"username": "Admin1", "password": "SecurePassword!123"},
            HTTP_X_CSRFTOKEN=csrf_token,
        )

        self.assertRedirects(response, reverse("user_list"))
        self.assertEqual(self.client.session["username"], "admin1")
        mock_post.assert_called_once()
        self.assertEqual(mock_get.call_count, 2)
        self.assertEqual(
            mock_get.call_args.kwargs["headers"]["Authorization"],
            "Bearer signed-api-token",
        )

    @patch("scoreboard.views.requests.post")
    def test_login_failure_is_reported_without_creating_a_session(self, mock_post):
        mock_post.return_value = Mock(status_code=401)

        login_page = self.client.get(reverse("login"))
        response = self.client.post(
            reverse("login"),
            {"username": "ref1", "password": "wrong"},
            HTTP_X_CSRFTOKEN=login_page.cookies["csrftoken"].value,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid username or password.")
        self.assertNotIn("access_token", self.client.session)

    def test_login_form_rejects_post_without_csrf_token(self):
        response = self.client.post(
            reverse("login"),
            {"username": "admin", "password": "SecurePassword!123"},
        )

        self.assertEqual(response.status_code, 403)

    def test_referee_cannot_open_admin_account_screen(self):
        session = self.client.session
        session["username"] = "ref1"
        session["role"] = "referee"
        session["access_token"] = "referee-token"
        session.save()

        response = self.client.get(reverse("user_list"))

        self.assertRedirects(response, reverse("login"))


class PublicSignupViewTests(SimpleTestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)

    def test_login_page_welcomes_user_and_links_to_signup(self):
        response = self.client.get(reverse("login"))

        self.assertContains(response, "Welcome to AQM Scoreboard")
        self.assertContains(response, "Don't have an account?")
        self.assertContains(response, reverse("signup"))

    @patch("scoreboard.views.requests.post")
    def test_signup_creates_viewer_account_and_prompts_sign_in(self, mock_post):
        mock_post.return_value = Mock(status_code=201)
        signup_page = self.client.get(reverse("signup"))

        self.assertContains(signup_page, '<label for="signup-role">Role</label>', html=True)
        self.assertContains(
            signup_page,
            '<select id="signup-role" disabled><option selected>Viewer</option></select>',
            html=True,
        )
        self.assertContains(signup_page, "Public sign-up creates Viewer accounts only.")

        response = self.client.post(
            reverse("signup"),
            {
                "full_name": "Alex Example",
                "mobile_number": "+91 (98765) 43210",
                "password": "A-strong-password-123",
                "password_confirm": "A-strong-password-123",
                "role": "administrator",
            },
            HTTP_X_CSRFTOKEN=signup_page.cookies["csrftoken"].value,
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Your account is ready")
        self.assertEqual(
            mock_post.call_args.kwargs["json"],
            {
                "full_name": "Alex Example",
                "mobile_number": "+919876543210",
                "password": "A-strong-password-123",
            },
        )
        self.assertNotIn("role", mock_post.call_args.kwargs["json"])

    @patch("scoreboard.views.requests.post")
    def test_signup_duplicate_mobile_displays_sign_in_guidance(self, mock_post):
        mock_post.return_value = Mock(status_code=409)
        signup_page = self.client.get(reverse("signup"))

        response = self.client.post(
            reverse("signup"),
            {
                "full_name": "Alex Example",
                "mobile_number": "9876543210",
                "password": "A-strong-password-123",
                "password_confirm": "A-strong-password-123",
            },
            HTTP_X_CSRFTOKEN=signup_page.cookies["csrftoken"].value,
        )

        self.assertContains(response, "already exists. Please sign in.")

    @patch("scoreboard.views.requests.post")
    def test_signup_rejects_mismatched_passwords_without_api_call(self, mock_post):
        signup_page = self.client.get(reverse("signup"))

        response = self.client.post(
            reverse("signup"),
            {
                "full_name": "Alex Example",
                "mobile_number": "9876543210",
                "password": "A-strong-password-123",
                "password_confirm": "A-different-password-123",
            },
            HTTP_X_CSRFTOKEN=signup_page.cookies["csrftoken"].value,
        )

        self.assertContains(response, "The passwords do not match.")
        mock_post.assert_not_called()


class AccountManagementViewTests(SimpleTestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        login_page = self.client.get(reverse("login"))
        csrf_token = login_page.cookies["csrftoken"].value
        current_user_response = Mock(status_code=200)
        current_user_response.json.return_value = {
            "id": 1,
            "username": "admin1",
            "role": "administrator",
        }
        account_list_response = Mock(status_code=200)
        account_list_response.json.return_value = [
            {"id": 1, "username": "admin1", "role": "administrator", "is_active": True}
        ]
        with patch("scoreboard.views.requests.post") as mock_post:
            with patch("scoreboard.views.requests.get") as mock_get:
                mock_post.return_value = Mock(status_code=200)
                mock_post.return_value.json.return_value = {"access_token": "admin-token"}
                mock_get.side_effect = [current_user_response, account_list_response]
                response = self.client.post(
                    reverse("login"),
                    {"username": "admin1", "password": "SecurePassword!123"},
                    HTTP_X_CSRFTOKEN=csrf_token,
                    follow=True,
                )
        self.assertEqual(response.status_code, 200)

    @patch("scoreboard.views.requests.get")
    @patch("scoreboard.views.requests.post")
    def test_admin_can_create_account_through_api(self, mock_post, mock_get):
        mock_post.return_value = Mock(status_code=201)
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = [
            {"id": 1, "username": "admin1", "role": "administrator", "is_active": True}
        ]
        csrf_token = self.client.get(reverse("user_list")).cookies["csrftoken"].value

        response = self.client.post(
            reverse("create_user"),
            {
                "username": "ref2",
                "password": "New-Secure-Password-123",
                "role": "referee",
            },
            HTTP_X_CSRFTOKEN=csrf_token,
        )

        self.assertRedirects(response, reverse("user_list"))
        self.assertEqual(mock_post.call_args.kwargs["headers"]["Authorization"], "Bearer admin-token")
        self.assertEqual(
            mock_post.call_args.kwargs["json"],
            {
                "username": "ref2",
                "password": "New-Secure-Password-123",
                "role": "referee",
            },
        )

    @patch("scoreboard.views.requests.get")
    def test_admin_account_form_lists_roles_with_correct_spelling(self, mock_get):
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = [
            {"id": 2, "username": "ref2", "role": "referee", "is_active": True}
        ]

        response = self.client.get(reverse("user_list"))

        self.assertContains(response, '<label for="new-role">Role</label>', html=True)
        role_select = response.content.decode().split(
            '<select id="new-role" name="role">', 1
        )[1].split("</select>", 1)[0]
        self.assertLess(
            role_select.index(">Administrator</option>"),
            role_select.index(">Viewer</option>"),
        )
        self.assertLess(role_select.index(">Viewer</option>"), role_select.index(">Referee</option>"))

    @patch("scoreboard.views.requests.get")
    @patch("scoreboard.views.requests.post")
    def test_api_failure_is_not_reported_as_success(self, mock_post, mock_get):
        mock_post.side_effect = requests.ConnectionError("API is down")
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = [
            {"id": 1, "username": "admin1", "role": "administrator", "is_active": True}
        ]
        csrf_token = self.client.get(reverse("user_list")).cookies["csrftoken"].value

        response = self.client.post(
            reverse("create_user"),
            {
                "username": "ref2",
                "password": "New-Secure-Password-123",
                "role": "referee",
            },
            HTTP_X_CSRFTOKEN=csrf_token,
        )

        self.assertRedirects(response, reverse("user_list"))
        self.assertIn(
            "The account service is unavailable. No account was created.",
            [str(message) for message in response.wsgi_request._messages],
        )

    @patch("scoreboard.views.requests.get")
    @patch("scoreboard.views.requests.post")
    def test_expired_api_session_clears_ui_session(self, mock_post, mock_get):
        mock_post.return_value = Mock(status_code=401)
        mock_post.return_value.json.return_value = {"detail": "Authentication is required."}
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = [
            {"id": 1, "username": "admin1", "role": "administrator", "is_active": True}
        ]
        csrf_token = self.client.get(reverse("user_list")).cookies["csrftoken"].value

        response = self.client.post(
            reverse("create_user"),
            {
                "username": "ref2",
                "password": "New-Secure-Password-123",
                "role": "referee",
            },
            HTTP_X_CSRFTOKEN=csrf_token,
        )

        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("access_token", self.client.session)


class SprintThreeAdminWorkflowTests(SimpleTestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.defaults["HTTP_HOST"] = "localhost"
        login_page = self.client.get(reverse("login"))
        csrf = login_page.cookies["csrftoken"].value
        current_user = Mock(status_code=200)
        current_user.json.return_value = {
            "id": 1,
            "username": "admin1",
            "role": "administrator",
        }
        with patch("scoreboard.views.requests.post") as mock_post:
            with patch("scoreboard.views.requests.get") as mock_get:
                mock_post.return_value = Mock(status_code=200)
                mock_post.return_value.json.return_value = {"access_token": "admin-token"}
                mock_get.return_value = current_user
                self.client.post(
                    reverse("login"),
                    {"username": "admin1", "password": "SecurePassword!123"},
                    HTTP_X_CSRFTOKEN=csrf,
                )

    @patch("scoreboard.views.requests.get")
    def test_ground_management_page_uses_api_data(self, mock_get):
        grounds_response = Mock(status_code=200)
        grounds_response.json.return_value = [
            {"id": 1, "name": "North Ground", "description": None, "is_active": True}
        ]
        branches_response = Mock(status_code=200)
        branches_response.json.return_value = [
            {"id": 1, "name": "North", "is_active": True}
        ]
        mock_get.side_effect = [grounds_response, branches_response]

        response = self.client.get(reverse("ground_management"), HTTP_HOST="localhost")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "North Ground")
        self.assertContains(response, "North")
        self.assertEqual(mock_get.call_args.kwargs["headers"]["Authorization"], "Bearer admin-token")

    @patch("scoreboard.views.requests.get")
    def test_branch_management_page_uses_api_data(self, mock_get):
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = [
            {"id": 1, "name": "North", "is_active": True}
        ]

        response = self.client.get(reverse("branch_management"), HTTP_HOST="localhost")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "North")
        self.assertContains(response, "Add branch")

    @patch("scoreboard.views.requests.get")
    @patch("scoreboard.views.requests.post")
    def test_admin_creates_branch_owned_team_via_api(self, mock_post, mock_get):
        branches_response = Mock(status_code=200)
        branches_response.json.return_value = [
            {"id": 3, "name": "West", "is_active": True}
        ]
        mock_get.return_value = branches_response
        mock_post.return_value = Mock(status_code=201)
        csrf = self.client.get(reverse("login")).cookies["csrftoken"].value

        response = self.client.post(
            reverse("create_team"),
            {"branch_id": "3", "name": "Falcons", "organization": "Local"},
            HTTP_X_CSRFTOKEN=csrf,
        )

        self.assertRedirects(response, reverse("team_management"))
        self.assertEqual(
            mock_post.call_args.kwargs["json"],
            {"branch_id": 3, "name": "Falcons", "organization": "Local"},
        )

    @patch("scoreboard.views.requests.get")
    @patch("scoreboard.views.requests.post")
    def test_admin_schedules_match_via_api(self, mock_post, mock_get):
        responses = [
            Mock(status_code=200),
            Mock(status_code=200),
            Mock(status_code=200),
            Mock(status_code=200),
        ]
        responses[0].json.return_value = [
            {"id": 1, "name": "Falcons"},
            {"id": 2, "name": "Tigers"},
        ]
        responses[1].json.return_value = [{"id": 1, "name": "North Ground"}]
        responses[2].json.return_value = [{"id": 2, "username": "ref1"}]
        responses[3].json.return_value = [
            {
                "id": 8,
                "name": "Chess",
                "sport": "chess",
                "tournament_id": 3,
                "tournament_name": "AQM Cup",
            }
        ]
        account_list = Mock(status_code=200)
        account_list.json.return_value = []
        mock_get.side_effect = [*responses, account_list]
        mock_post.return_value = Mock(status_code=201)
        csrf = self.client.get(reverse("login")).cookies["csrftoken"].value

        response = self.client.post(
            reverse("create_match"),
            {
                "home_team_id": "1",
                "away_team_id": "2",
                "ground_id": "1",
                "referee_user_id": "2",
                "competition_id": "8",
                "scheduled_start_at": "2026-12-06T09:00",
                "scheduled_duration_minutes": "120",
            },
            HTTP_X_CSRFTOKEN=csrf,
        )

        self.assertRedirects(response, reverse("admin_match_list"))
        self.assertEqual(mock_post.call_args.args[0], "http://127.0.0.1:8001/api/admin/matches")
        sent = mock_post.call_args.kwargs["json"]
        self.assertEqual(sent["home_team_id"], 1)
        self.assertEqual(sent["away_team_id"], 2)
        self.assertEqual(sent["competition_id"], 8)
        self.assertIn("T09:00:00", sent["scheduled_start_at"])

    @patch("scoreboard.views.requests.get")
    @patch("scoreboard.views.requests.post")
    def test_schedule_conflict_is_reported_as_failure(self, mock_post, mock_get):
        teams_response = Mock(status_code=200)
        teams_response.json.return_value = [
            {"id": 1, "name": "Falcons"},
            {"id": 2, "name": "Tigers"},
        ]
        grounds_response = Mock(status_code=200)
        grounds_response.json.return_value = [{"id": 1, "name": "North Ground"}]
        referees_response = Mock(status_code=200)
        referees_response.json.return_value = [{"id": 2, "username": "ref1"}]
        competitions_response = Mock(status_code=200)
        competitions_response.json.return_value = [
            {
                "id": 8,
                "name": "Football",
                "sport": "football",
                "tournament_id": 3,
                "tournament_name": "AQM Cup",
            }
        ]
        mock_get.side_effect = [
            teams_response,
            grounds_response,
            referees_response,
            competitions_response,
        ]
        mock_post.return_value = Mock(status_code=409)
        mock_post.return_value.json.return_value = {
            "detail": "This ground has an overlapping scheduled or active match."
        }
        csrf = self.client.get(reverse("login")).cookies["csrftoken"].value

        response = self.client.post(
            reverse("create_match"),
            {
                "home_team_id": "1",
                "away_team_id": "2",
                "ground_id": "1",
                "referee_user_id": "2",
                "competition_id": "8",
                "scheduled_start_at": "2026-12-06T09:00",
                "scheduled_duration_minutes": "120",
            },
            HTTP_X_CSRFTOKEN=csrf,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "overlapping scheduled or active match")
        self.assertNotContains(response, "Match scheduled.")


class SprintFourRefereeWorkflowTests(SimpleTestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.defaults["HTTP_HOST"] = "localhost"
        login_page = self.client.get(reverse("login"))
        self.csrf = login_page.cookies["csrftoken"].value
        session = self.client.session
        session["username"] = "referee1"
        session["role"] = "referee"
        session["access_token"] = "referee-token"
        session.save()
        self.client.cookies["sessionid"] = session.session_key

    @staticmethod
    def match_data(status="live"):
        return {
            "id": 5,
            "home_team_id": 11,
            "home_team_name": "Falcons",
            "away_team_id": 12,
            "away_team_name": "Tigers",
            "ground_id": 3,
            "ground_name": "North Ground",
            "referee_user_id": 7,
            "referee_username": "referee1",
            "scheduled_start_at": "2026-12-06T09:00:00Z",
            "scheduled_duration_minutes": 120,
            "status": status,
            "home_score": 1,
            "away_score": 0,
            "events": [
                {
                    "id": 20,
                    "event_type": "goal",
                    "team_id": 11,
                    "team_name": "Falcons",
                    "minute": 7,
                    "period": "First half",
                    "actor_username": "referee1",
                    "created_at": "2026-12-06T09:07:00Z",
                    "is_active": True,
                    "correction_reason": None,
                }
            ],
        }

    @patch("scoreboard.views.requests.get")
    def test_referee_match_detail_shows_controls_score_and_event(self, mock_get):
        response_data = self.match_data()
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = response_data

        response = self.client.get(
            reverse("referee_match_detail", args=[5]),
            HTTP_HOST="localhost",
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Falcons vs Tigers - 1 - 0")
        self.assertContains(response, "Record a goal")
        self.assertContains(response, "Recorded by referee1")
        self.assertEqual(
            mock_get.call_args.kwargs["headers"]["Authorization"],
            "Bearer referee-token",
        )

    @patch("scoreboard.views.requests.post")
    def test_referee_can_submit_a_status_transition_with_csrf(self, mock_post):
        mock_post.return_value = Mock(status_code=200)
        mock_post.return_value.json.return_value = {}

        response = self.client.post(
            reverse("referee_update_status", args=[5]),
            {"status": "paused"},
            HTTP_X_CSRFTOKEN=self.csrf,
            HTTP_HOST="localhost",
        )

        self.assertRedirects(
            response,
            reverse("referee_match_detail", args=[5]),
            fetch_redirect_response=False,
        )
        self.assertEqual(mock_post.call_args.args[0], "http://127.0.0.1:8001/api/matches/5/status")
        self.assertEqual(mock_post.call_args.kwargs["json"], {"status": "paused"})
        self.assertEqual(mock_post.call_args.kwargs["headers"]["Authorization"], "Bearer referee-token")

    @patch("scoreboard.views.requests.get")
    @patch("scoreboard.views.requests.post")
    def test_referee_records_goal_and_correction_through_api(self, mock_post, mock_get):
        match_response = Mock(status_code=200)
        match_response.json.return_value = self.match_data()
        mock_get.return_value = match_response
        mock_post.return_value = Mock(status_code=201)

        goal_response = self.client.post(
            reverse("referee_record_goal", args=[5]),
            {"team_id": "12", "minute": "23", "period": "Second half"},
            HTTP_X_CSRFTOKEN=self.csrf,
            HTTP_HOST="localhost",
        )

        self.assertEqual(goal_response.status_code, 302)
        self.assertEqual(
            mock_post.call_args.kwargs["json"],
            {"team_id": 12, "minute": 23, "period": "Second half"},
        )
        mock_post.reset_mock()
        mock_post.return_value = Mock(status_code=200)

        correction_response = self.client.post(
            reverse("referee_correct_event", args=[5, 20]),
            {
                "team_id": "12",
                "minute": "24",
                "period": "Second half",
                "reason": "Corrected the scorer and time.",
            },
            HTTP_X_CSRFTOKEN=self.csrf,
            HTTP_HOST="localhost",
        )

        self.assertEqual(correction_response.status_code, 302)
        self.assertEqual(
            mock_post.call_args.args[0],
            "http://127.0.0.1:8001/api/matches/5/events/20/correction",
        )
        self.assertEqual(
            mock_post.call_args.kwargs["json"],
            {
                "team_id": 12,
                "minute": 24,
                "period": "Second half",
                "reason": "Corrected the scorer and time.",
                "remove": False,
            },
        )

    @patch("scoreboard.views.requests.get")
    @patch("scoreboard.views.requests.put")
    def test_referee_records_chess_result_through_api(self, mock_put, mock_get):
        fixture = self.match_data()
        fixture["sport"] = "chess"
        fixture["result"] = None
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = fixture
        mock_put.return_value = Mock(status_code=200)

        response = self.client.post(
            reverse("referee_record_result", args=[5]),
            {"outcome": "draw"},
            HTTP_X_CSRFTOKEN=self.csrf,
            HTTP_HOST="localhost",
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            mock_put.call_args.kwargs["json"],
            {"result": {"sport": "chess", "outcome": "draw"}},
        )

    @patch("scoreboard.views.requests.get")
    def test_referee_match_detail_shows_chess_result_form(self, mock_get):
        fixture = self.match_data()
        fixture["sport"] = "chess"
        fixture["result"] = None
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = fixture

        response = self.client.get(
            reverse("referee_match_detail", args=[5]),
            HTTP_HOST="localhost",
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Record Chess result")
        self.assertContains(response, "Draw")

    def test_referee_mutations_require_csrf(self):
        response = self.client.post(
            reverse("referee_update_status", args=[5]),
            {"status": "paused"},
            HTTP_HOST="localhost",
        )

        self.assertEqual(response.status_code, 403)


class SprintFourAdministratorCorrectionTests(SimpleTestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.defaults["HTTP_HOST"] = "localhost"
        login_page = self.client.get(reverse("login"))
        self.csrf = login_page.cookies["csrftoken"].value
        session = self.client.session
        session["username"] = "admin1"
        session["role"] = "administrator"
        session["access_token"] = "admin-token"
        session.save()
        self.client.cookies["sessionid"] = session.session_key

    @patch("scoreboard.views.requests.get")
    @patch("scoreboard.views.requests.post")
    def test_administrator_creates_tournament_from_management_page(self, mock_post, mock_get):
        responses = [Mock(status_code=200), Mock(status_code=200), Mock(status_code=200)]
        responses[0].json.return_value = []
        responses[1].json.return_value = []
        responses[2].json.return_value = []
        mock_get.side_effect = responses
        mock_post.return_value = Mock(status_code=201)

        response = self.client.post(
            reverse("tournament_management"),
            {"action": "create_tournament", "name": "AQM Cup", "description": "Annual"},
            HTTP_X_CSRFTOKEN=self.csrf,
            HTTP_HOST="localhost",
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            mock_post.call_args.args[0],
            "http://127.0.0.1:8001/api/admin/tournaments",
        )
        self.assertEqual(
            mock_post.call_args.kwargs["json"],
            {"name": "AQM Cup", "description": "Annual"},
        )

    @patch("scoreboard.views.requests.get")
    def test_administrator_match_operations_page_shows_event_controls(self, mock_get):
        response_data = SprintFourRefereeWorkflowTests.match_data()
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = response_data

        response = self.client.get(
            reverse("admin_match_operations", args=[5]),
            HTTP_HOST="localhost",
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Falcons vs Tigers - 1 - 0")
        self.assertContains(response, "Remove event")
        self.assertContains(response, "Save correction")

    @patch("scoreboard.views.requests.get")
    @patch("scoreboard.views.requests.put")
    def test_administrator_can_correct_a_chess_result(self, mock_put, mock_get):
        fixture = SprintFourRefereeWorkflowTests.match_data()
        fixture["sport"] = "chess"
        fixture["result"] = {"sport": "chess", "outcome": "home_win"}
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = fixture
        mock_put.return_value = Mock(status_code=200)

        response = self.client.post(
            reverse("admin_record_result", args=[5]),
            {"outcome": "draw", "reason": "Referee corrected the result."},
            HTTP_X_CSRFTOKEN=self.csrf,
            HTTP_HOST="localhost",
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            mock_put.call_args.kwargs["json"],
            {
                "result": {"sport": "chess", "outcome": "draw"},
                "reason": "Referee corrected the result.",
            },
        )

    @patch("scoreboard.views.requests.get")
    def test_administrator_audit_page_shows_actor_and_reason(self, mock_get):
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = [
            {
                "id": 8,
                "actor_username": "admin1",
                "entity_type": "match_event",
                "entity_id": 20,
                "operation": "event_corrected",
                "before_values": {"minute": 7},
                "after_values": {"minute": 8},
                "reason": "Corrected the reported minute.",
                "created_at": "2026-12-06T09:10:00Z",
            }
        ]

        response = self.client.get(
            reverse("admin_match_history", args=[5]),
            HTTP_HOST="localhost",
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "admin1")
        self.assertContains(response, "Corrected the reported minute.")

    @patch("scoreboard.views.requests.get")
    @patch("scoreboard.views.requests.post")
    def test_administrator_can_correct_a_match_event(self, mock_post, mock_get):
        match_response = Mock(status_code=200)
        match_response.json.return_value = SprintFourRefereeWorkflowTests.match_data()
        mock_get.return_value = match_response
        mock_post.return_value = Mock(status_code=200)

        response = self.client.post(
            reverse("admin_correct_event", args=[5, 20]),
            {
                "team_id": "12",
                "minute": "24",
                "period": "Second half",
                "reason": "Administrator corrected the match report.",
            },
            HTTP_X_CSRFTOKEN=self.csrf,
            HTTP_HOST="localhost",
        )

        self.assertRedirects(
            response,
            reverse("admin_match_operations", args=[5]),
            fetch_redirect_response=False,
        )
        self.assertEqual(
            mock_post.call_args.args[0],
            "http://127.0.0.1:8001/api/matches/5/events/20/correction",
        )
        self.assertEqual(
            mock_post.call_args.kwargs["json"],
            {
                "team_id": 12,
                "minute": 24,
                "period": "Second half",
                "reason": "Administrator corrected the match report.",
                "remove": False,
            },
        )
        self.assertEqual(mock_post.call_args.kwargs["headers"]["Authorization"], "Bearer admin-token")

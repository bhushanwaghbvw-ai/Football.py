from unittest.mock import Mock, patch

from django.test import Client, SimpleTestCase
from django.urls import reverse
import requests


class PublicAndLoginViewTests(SimpleTestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)

    def test_home_is_public_and_shows_sprint_progress(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Football Match Scoreboard")
        self.assertContains(response, "Public match listings")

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

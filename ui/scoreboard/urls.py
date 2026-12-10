from django.urls import path

from scoreboard import views


urlpatterns = [
    path("", views.home, name="home"),
    path("public/matches/", views.public_match_scores, name="public_match_scores"),
    path("public/fixtures/<int:match_id>/", views.public_fixture_data, name="public_fixture_data"),
    path("fixtures/<int:match_id>/", views.fixture_detail, name="fixture_detail"),
    path("health/", views.health, name="health"),
    path("login/", views.login_view, name="login"),
    path("signup/", views.signup_view, name="signup"),
    path("logout/", views.logout_view, name="logout"),
    path("admin/users/", views.user_list, name="user_list"),
    path("admin/users/create/", views.create_user, name="create_user"),
    path("admin/users/<int:user_id>/update/", views.update_user, name="update_user"),
    path("admin/branches/", views.branch_management, name="branch_management"),
    path("admin/branches/create/", views.create_branch, name="create_branch"),
    path("admin/branches/<int:branch_id>/update/", views.update_branch, name="update_branch"),
    path("admin/grounds/", views.ground_management, name="ground_management"),
    path("admin/grounds/create/", views.create_ground, name="create_ground"),
    path("admin/grounds/<int:ground_id>/update/", views.update_ground, name="update_ground"),
    path("admin/teams/", views.team_management, name="team_management"),
    path("admin/teams/create/", views.create_team, name="create_team"),
    path("admin/teams/<int:team_id>/update/", views.update_team, name="update_team"),
    path("admin/matches/", views.admin_match_list, name="admin_match_list"),
    path("admin/tournaments/", views.tournament_management, name="tournament_management"),
    path("admin/matches/create/", views.create_match, name="create_match"),
    path("admin/matches/<int:match_id>/edit/", views.edit_match, name="edit_match"),
    path("admin/matches/<int:match_id>/history/", views.admin_match_history, name="admin_match_history"),
    path(
        "admin/matches/<int:match_id>/operations/",
        views.admin_match_operations,
        name="admin_match_operations",
    ),
    path(
        "admin/matches/<int:match_id>/result/",
        views.admin_record_result,
        name="admin_record_result",
    ),
    path(
        "admin/matches/<int:match_id>/events/<int:event_id>/correct/",
        views.admin_correct_event,
        name="admin_correct_event",
    ),
    path("referee/matches/", views.referee_match_list, name="referee_match_list"),
    path("referee/matches/<int:match_id>/", views.referee_match_detail, name="referee_match_detail"),
    path(
        "referee/matches/<int:match_id>/status/",
        views.referee_update_status,
        name="referee_update_status",
    ),
    path(
        "referee/matches/<int:match_id>/goals/",
        views.referee_record_goal,
        name="referee_record_goal",
    ),
    path(
        "referee/matches/<int:match_id>/result/",
        views.referee_record_result,
        name="referee_record_result",
    ),
    path(
        "referee/matches/<int:match_id>/events/<int:event_id>/correct/",
        views.referee_correct_event,
        name="referee_correct_event",
    ),
]

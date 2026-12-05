from django.urls import path

from scoreboard import views


urlpatterns = [
    path("", views.home, name="home"),
    path("health/", views.health, name="health"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("admin/users/", views.user_list, name="user_list"),
    path("admin/users/create/", views.create_user, name="create_user"),
    path("admin/users/<int:user_id>/update/", views.update_user, name="update_user"),
    path("admin/grounds/", views.ground_management, name="ground_management"),
    path("admin/grounds/create/", views.create_ground, name="create_ground"),
    path("admin/grounds/<int:ground_id>/update/", views.update_ground, name="update_ground"),
    path("admin/teams/", views.team_management, name="team_management"),
    path("admin/teams/create/", views.create_team, name="create_team"),
    path("admin/teams/<int:team_id>/update/", views.update_team, name="update_team"),
    path("admin/matches/", views.admin_match_list, name="admin_match_list"),
    path("admin/matches/create/", views.create_match, name="create_match"),
    path("admin/matches/<int:match_id>/edit/", views.edit_match, name="edit_match"),
]

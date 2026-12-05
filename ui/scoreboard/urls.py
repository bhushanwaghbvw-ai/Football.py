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
]

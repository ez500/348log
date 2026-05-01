from django.urls import path

from . import views

app_name = 'blog'

urlpatterns = [
    path("", views.index, name="index"),
    path("create/", views.create_post, name="create"),
    path("<int:pk>/", views.post_detail, name="detail"),
    path("<int:pk>/edit/", views.edit_post, name="edit"),
    path("<int:pk>/delete/", views.delete_post, name="delete_post"),
    path("<int:pk>/like/", views.like_post, name="like_post"),
    path("comment/<int:pk>/like/", views.like_comment, name="like_comment"),
    path("comment/<int:pk>/delete/", views.delete_comment, name="delete_comment"),
    path("comment/<int:pk>/pin/", views.pin_comment, name="pin_comment"),
    path("comment/<int:pk>/edit/", views.edit_comment, name="edit_comment"),
    path("user/<str:username>/", views.user_profile, name="user_profile"),
    path("register/", views.register, name="register"),
]

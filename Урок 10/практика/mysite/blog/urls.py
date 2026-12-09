from django.urls import path

from . import views

app_name = "blog"

urlpatterns = [
    path("hello/", views.hello, name="hello"),
    path("", views.post_list, name="post_list"),
    path("posts/<int:pk>/", views.post_detail, name="post_detail"),
    path("api/posts/", views.post_list_json, name="post_list_json"),
]

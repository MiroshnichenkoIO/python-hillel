"""Диспетчер маршрутів: у Django він винесений в окремий файл."""

from django.urls import path

from . import views

urlpatterns = [
    path("books/", views.book_list, name="book_list"),
    path("books/new/", views.book_create, name="book_create"),
    path("books/<int:book_id>/", views.book_detail, name="book_detail"),
    path("api/books/", views.book_api, name="book_api"),
]

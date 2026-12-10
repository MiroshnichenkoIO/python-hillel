from django.urls import path

from .views import BatchDetailView, BatchListView, UploadView

app_name = "imports"

urlpatterns = [
    path("", BatchListView.as_view(), name="batch_list"),
    path("upload/", UploadView.as_view(), name="upload"),
    path("<int:pk>/", BatchDetailView.as_view(), name="batch_detail"),
]

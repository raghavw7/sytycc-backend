from django.urls import path

from .views import SubmissionCreate, SubmissionDetail

urlpatterns = [
    path("", SubmissionCreate.as_view(), name="submission-create"),
    path("<uuid:pk>/", SubmissionDetail.as_view(), name="submission-detail"),
]

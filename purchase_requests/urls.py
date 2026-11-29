from django.urls import path
from . import views


app_name = "purchase_requests"

urlpatterns = [
    path(
        "",
        views.RequestListView.as_view(),
        name="requests",
    ),
    path(
        "statistics/",
        views.statistics,
        name="statistics",
    ),
    path(
        "create/",
        views.RequestCreateView.as_view(),
        name="request_create",
    ),
    path(
        "<int:request_id>/edit/",
        views.RequestUpdateView.as_view(),
        name="request_update",
    ),
    path(
        "<int:request_id>/cancel/",
        views.request_cancel,
        name="request_cancel",
    ),
    path(
        "<int:request_id>/",
        views.request_detail_by_id,
        name="request_detail_by_id",
    ),
    path(
        "<slug:slug>/",
        views.RequestDetailView.as_view(),
        name="request_detail",
    ),
]

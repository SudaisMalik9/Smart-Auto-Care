
from django.urls import path

from .views import (
    AppointmentListCreateView,
    AppointmentDetailView,
    AppointmentConfirmView,
    AppointmentRejectView,
    AppointmentCancelView,
    AppointmentAlternativeListCreateView,
    AppointmentAlternativeRespondView,
    AppointmentMechanicAssignmentView,
    AppointmentStartView,
    AppointmentCompleteView,
)

urlpatterns = [
    path(
        "",
        AppointmentListCreateView.as_view(),
        name="appointment-list-create",
    ),
    path(
        "<int:appointment_id>/",
        AppointmentDetailView.as_view(),
        name="appointment-detail",
    ),
    path(
        "<int:appointment_id>/confirm/",
        AppointmentConfirmView.as_view(),
        name="appointment-confirm",
    ),
    path(
        "<int:appointment_id>/reject/",
        AppointmentRejectView.as_view(),
        name="appointment-reject",
    ),
    path(
        "<int:appointment_id>/cancel/",
        AppointmentCancelView.as_view(),
        name="appointment-cancel",
    ),
    path(
        "<int:appointment_id>/alternatives/",
        AppointmentAlternativeListCreateView.as_view(),
        name="appointment-alternatives",
    ),
    path(
        "<int:appointment_id>/alternatives/<int:alternative_id>/respond/",
        AppointmentAlternativeRespondView.as_view(),
        name="appointment-alternative-respond",
    ),
    path(
        "<int:appointment_id>/assign-mechanic/",
        AppointmentMechanicAssignmentView.as_view(),
        name="appointment-assign-mechanic",
    ),
    path(
        "<int:appointment_id>/start/",
        AppointmentStartView.as_view(),
        name="appointment-start",
    ),
    path(
        "<int:appointment_id>/complete/",
        AppointmentCompleteView.as_view(),
        name="appointment-complete",
    ),
]

from django.urls import path

from .views import (
    AssistanceCategoryListView,
    AssistanceRequestListCreateView,
    AssistanceRequestDetailView,
    AvailableMechanicsView,
    RequestMechanicView,
    AcceptAssistanceRequestView,
    ResolveAssistanceRequestView,
)

urlpatterns = [
    path("categories/", AssistanceCategoryListView.as_view()),
    path("requests/", AssistanceRequestListCreateView.as_view()),
    path("requests/<int:pk>/", AssistanceRequestDetailView.as_view()),
    path("mechanics/available/", AvailableMechanicsView.as_view()),
    path("requests/<int:pk>/request-mechanic/", RequestMechanicView.as_view()),
    path("requests/<int:pk>/accept/", AcceptAssistanceRequestView.as_view()),
    path("requests/<int:pk>/resolve/", ResolveAssistanceRequestView.as_view()),
]
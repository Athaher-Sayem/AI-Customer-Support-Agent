from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AnalyticsOverviewView,
    ConversationViewSet,
    KnowledgeGapViewSet,
    OnboardingActionsView,
    OverviewView,
    TestChatView,
    TicketViewSet,
)

router = DefaultRouter()
router.register("tickets", TicketViewSet, basename="ticket")
router.register("conversations", ConversationViewSet, basename="conversation")
router.register("knowledge-gaps", KnowledgeGapViewSet, basename="knowledge-gap")

urlpatterns = [
    path("dashboard/test-chat/", TestChatView.as_view(), name="dashboard-test-chat"),
    path("dashboard/overview/", OverviewView.as_view(), name="dashboard-overview"),
    path(
        "dashboard/onboarding/actions/",
        OnboardingActionsView.as_view(),
        name="dashboard-onboarding-actions",
    ),
    path(
        "dashboard/analytics/overview/",
        AnalyticsOverviewView.as_view(),
        name="dashboard-analytics-overview",
    ),
    path("dashboard/", include(router.urls)),
]

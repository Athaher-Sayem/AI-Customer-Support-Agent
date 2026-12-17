from django.urls import path

from .views import (
    MessageFeedbackView,
    SessionCreateView,
    SessionCsatView,
    SessionMessagesView,
    WidgetConfigView,
)

urlpatterns = [
    path("chat/widget-config/", WidgetConfigView.as_view(), name="chat-widget-config"),
    path("chat/sessions/", SessionCreateView.as_view(), name="chat-session-create"),
    path(
        "chat/sessions/<uuid:public_id>/messages/",
        SessionMessagesView.as_view(),
        name="chat-session-messages",
    ),
    path(
        "chat/sessions/<uuid:public_id>/csat/",
        SessionCsatView.as_view(),
        name="chat-session-csat",
    ),
    path(
        "chat/messages/<int:pk>/feedback/",
        MessageFeedbackView.as_view(),
        name="chat-message-feedback",
    ),
]

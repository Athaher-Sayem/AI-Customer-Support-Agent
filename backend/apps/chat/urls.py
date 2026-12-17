from django.urls import path

from .views import SessionCreateView, SessionMessagesView

urlpatterns = [
    path("chat/sessions/", SessionCreateView.as_view(), name="chat-session-create"),
    path(
        "chat/sessions/<uuid:public_id>/messages/",
        SessionMessagesView.as_view(),
        name="chat-session-messages",
    ),
]

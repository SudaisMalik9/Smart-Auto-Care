
from django.urls import path

from .views import (
    AvailableWorkshopsView,
    ConversationListCreateView,
    ConversationMessagesView,
)

urlpatterns = [
    # List available workshops for customers
    path(
        "workshops/",
        AvailableWorkshopsView.as_view(),
        name="chat-workshops",
    ),

    # List or create conversations
    path(
        "conversations/",
        ConversationListCreateView.as_view(),
        name="conversation-list-create",
    ),

    # Retrieve or send messages
    path(
        "conversations/<int:conversation_id>/messages/",
        ConversationMessagesView.as_view(),
        name="conversation-messages",
    ),
]

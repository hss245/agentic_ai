from django.urls import path
from . import views
app_name = "chat"

urlpatterns = [
    path("start/agent/<int:agent_id>/", views.start_agent_chat, name="start_agent"),
    path("start/general/", views.start_general_chat, name="start_general"),
    path("start/session/", views.start_session_chat, name="start_session"),
    path("c/<int:conv_id>/", views.conversation_view, name="conversation"),
    path("c/<int:conv_id>/send/", views.send_message, name="send"),
    path("c/<int:conv_id>/upload/", views.session_upload, name="session_upload"),
    path("c/<int:conv_id>/docs/", views.session_doc_list, name="session_docs"),
    path("c/<int:conv_id>/delete/", views.delete_conversation, name="delete"),
]
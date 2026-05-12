from django.urls import path
from . import views

app_name = "admin_panel"

urlpatterns = [
    path("", views.admin_dashboard, name="dashboard"),

    path("users/", views.users_list, name="users_list"),
    path("users/create/", views.user_create, name="user_create"),
    path("users/<int:user_id>/", views.user_detail, name="user_detail"),
    path("users/<int:user_id>/assign/", views.user_assign, name="user_assign"),
    path("users/<int:user_id>/unassign/", views.user_unassign, name="user_unassign"),
    path("users/<int:user_id>/delete/", views.user_delete, name="user_delete"),

    path("agents/", views.agents_list, name="agents_list"),
    path("agents/create/", views.agent_create, name="agent_create"),
    path("agents/<int:agent_id>/", views.agent_detail, name="agent_detail"),
    path("agents/<int:agent_id>/edit/", views.agent_edit, name="agent_edit"),
    path("agents/<int:agent_id>/upload/", views.agent_upload_docs, name="agent_upload_docs"),
    path("agents/<int:agent_id>/delete/", views.agent_delete, name="agent_delete"),
    path("agents/<int:agent_id>/doc/<int:doc_id>/remove/", views.agent_remove_doc, name="agent_remove_doc"),

    path("rankings/", views.rankings, name="rankings"),

    # progress API (used by agent-detail and session chat)
    path("batches/<int:batch_id>/progress/", views.batch_progress, name="batch_progress"),
]

from django.contrib import admin
from .models import Conversation, Message, SessionDocument

@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "kind", "agent", "title", "updated_at")
    list_filter = ("kind",)

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("conversation", "role", "created_at")

@admin.register(SessionDocument)
class SessionDocumentAdmin(admin.ModelAdmin):
    list_display = ("original_name", "conversation", "ingested", "chunks_indexed")
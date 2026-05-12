from __future__ import annotations
import uuid
from django.conf import settings
from django.db import models

def session_doc_upload_to(instance, filename):
    return f"session_docs/conv_{instance.conversation_id}/{filename}"

class Conversation(models.Model):
    KIND_AGENT = "agent" 
    KIND_GENERAL = "general"
    KIND_SESSION = "session"
    KIND_CHOICES = [(KIND_AGENT, "Agent"), (KIND_GENERAL, "General"), (KIND_SESSION, "Session")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversations")
    kind = models.CharField(max_length=20, choices=KIND_CHOICES)
    agent = models.ForeignKey("agents.Agent", on_delete=models.SET_NULL, null=True, blank=True, related_name="conversations", help_text="Only set when kind=AGENT.",)
    title = models.CharField(max_length=200, blank=True)
    session_collection = models.CharField(max_length=120, blank=True, help_text="Chroma collection name for session-agent chats.",)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["-updated_at"]
    def __str__(self):
        return f"{self.get_kind_display()} #{self.pk}: {self.title or 'Untitled'}"
    @property
    def display_name(self) -> str:
        if self.kind == self.KIND_AGENT and self.agent:
            return self.agent.name
        if self.kind == self.KIND_GENERAL:
            return "General"
        return "Session"
    def ensure_session_collection(self) -> str:
        if self.kind != self.KIND_SESSION:
            return ""
        if not self.session_collection:
            self.session_collection = f"session_{uuid.uuid4().hex[:16]}"
            self.save(update_fields=["session_collection"])
        return self.session_collection

class Message(models.Model):
    ROLE_USER = "user"
    ROLE_ASSISTANT = "assistant"
    ROLE_SYSTEM = "system"
    ROLE_CHOICES = [(ROLE_USER, "User"), (ROLE_ASSISTANT, "Assistant"), (ROLE_SYSTEM, "System")]
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    content = models.TextField()
    meta = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["created_at"]

class SessionDocument(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="session_documents")
    file = models.FileField(upload_to=session_doc_upload_to)
    original_name = models.CharField(max_length=500)
    ingested = models.BooleanField(default=False)
    chunks_indexed = models.PositiveIntegerField(default=0)
    ingestion_error = models.TextField(blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-uploaded_at"]
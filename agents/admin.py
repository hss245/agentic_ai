from django.contrib import admin
from .models import Agent, AgentAssignment, AgentDocument, AgentUsage


@admin.register(Agent)
class AgentAdmin(admin.ModelAdmin):
    list_display = ("name", "product_owner", "status", "created_at")
    search_fields = ("name", "product_owner")
    list_filter = ("status",)


@admin.register(AgentDocument)
class AgentDocumentAdmin(admin.ModelAdmin):
    list_display = ("original_name", "agent", "ingested", "chunks_indexed", "uploaded_at")
    list_filter = ("ingested",)


@admin.register(AgentAssignment)
class AgentAssignmentAdmin(admin.ModelAdmin):
    list_display = ("user", "agent", "assigned_at")


@admin.register(AgentUsage)
class AgentUsageAdmin(admin.ModelAdmin):
    list_display = ("agent", "user", "invocation_type", "created_at")
    list_filter = ("invocation_type",)

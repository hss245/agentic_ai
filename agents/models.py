from django.conf import settings
from django.db import models
from django.utils import timezone


def agent_doc_upload_to(instance, filename):
    return f"agent_docs/agent_{instance.agent_id}/{filename}"


class Agent(models.Model):
    """
    A subject-matter expert backed by a vector store collection.

    ``system_prompt`` defines the agent's persona and behaviour in natural
    language. At runtime it is wrapped by a fixed "guard frame" (see
    ``llm/prompts.py::build_agent_system_prompt``) that enforces:
        - answer ONLY from the retrieved CONTEXT
        - reply with literal "None" when context is insufficient
    The admin's prompt therefore controls *how* the agent writes, while
    the guard frame controls *what* it is allowed to draw on.
    """
    STATUS_ACTIVE = "active"
    STATUS_INDEXING = "indexing"
    STATUS_ERROR = "error"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, "Active"),
        (STATUS_INDEXING, "Indexing"),
        (STATUS_ERROR, "Error"),
    ]

    name = models.CharField(max_length=120, unique=True)
    product_owner = models.CharField(max_length=200)
    system_prompt = models.TextField(
        blank=True,
        help_text=(
            "Natural-language instructions that shape this agent's persona, "
            "expertise, tone, and answer style. Anti-hallucination rules "
            "(context-only + 'return None' when unknown) are applied "
            "automatically on top of whatever you write here."
        ),
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="agents_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def collection_name(self) -> str:
        return f"agent_{self.pk}"


class AgentDocument(models.Model):
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="documents")
    file = models.FileField(upload_to=agent_doc_upload_to)
    original_name = models.CharField(max_length=500)
    mime_type = models.CharField(max_length=120, blank=True)
    ingested = models.BooleanField(default=False)
    ingestion_error = models.TextField(blank=True)
    chunks_indexed = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return f"{self.original_name} ({self.agent.name})"


class AgentAssignment(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE, related_name="agent_assignments",
    )
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="assignments")
    assigned_at = models.DateTimeField(auto_now_add=True)
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="agent_assignments_made",
    )

    class Meta:
        unique_together = ("user", "agent")
        ordering = ["-assigned_at"]


class AgentUsage(models.Model):
    INVOCATION_DIRECT = "direct"
    INVOCATION_ORCHESTRATED = "orchestrated"
    INVOCATION_VALIDATOR = "validator"
    INVOCATION_CHOICES = [
        (INVOCATION_DIRECT, "Direct"),
        (INVOCATION_ORCHESTRATED, "Orchestrated"),
        (INVOCATION_VALIDATOR, "Validator"),
    ]

    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="usages")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name="agent_usages",
    )
    invocation_type = models.CharField(max_length=20, choices=INVOCATION_CHOICES, default=INVOCATION_DIRECT)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [models.Index(fields=["agent", "created_at"])]


class IngestionBatch(models.Model):
    """
    Tracks a single upload-and-index batch so the UI can render a progress
    bar. One batch per click of "Upload & index". Covers both agent uploads
    and session uploads.

    Fields are deliberately denormalised (counts on the row itself) so
    progress polling is a single cheap SELECT.
    """
    STATUS_PENDING   = "pending"
    STATUS_RUNNING   = "running"
    STATUS_DONE      = "done"
    STATUS_FAILED    = "failed"
    STATUS_CHOICES = [
        (STATUS_PENDING,  "Pending"),
        (STATUS_RUNNING,  "Running"),
        (STATUS_DONE,     "Done"),
        (STATUS_FAILED,   "Failed"),
    ]

    SCOPE_AGENT   = "agent"
    SCOPE_SESSION = "session"
    SCOPE_CHOICES = [(SCOPE_AGENT, "Agent"), (SCOPE_SESSION, "Session")]

    scope = models.CharField(max_length=10, choices=SCOPE_CHOICES)

    # Either agent_id OR conversation_id will be set (matches scope).
    agent = models.ForeignKey(
        Agent, on_delete=models.CASCADE,
        null=True, blank=True,
        related_name="ingestion_batches",
    )
    conversation_id = models.BigIntegerField(null=True, blank=True)

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL, null=True, blank=True,
    )

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    total_files       = models.PositiveIntegerField(default=0)
    processed_files   = models.PositiveIntegerField(default=0)
    failed_files      = models.PositiveIntegerField(default=0)
    current_filename  = models.CharField(max_length=500, blank=True)
    error_message     = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def percent(self) -> int:
        if self.total_files == 0:
            return 0
        return int(round(100 * self.processed_files / self.total_files))

    @property
    def is_terminal(self) -> bool:
        return self.status in {self.STATUS_DONE, self.STATUS_FAILED}

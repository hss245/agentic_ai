from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("agents", "0001_initial"),
    ]

    operations = [
        migrations.RenameField(
            model_name="agent",
            old_name="description",
            new_name="system_prompt",
        ),
        migrations.AlterField(
            model_name="agent",
            name="system_prompt",
            field=models.TextField(
                blank=True,
                help_text=(
                    "Natural-language instructions that shape this agent's persona, "
                    "expertise, tone, and answer style. Anti-hallucination rules "
                    "(context-only + 'return None' when unknown) are applied "
                    "automatically on top of whatever you write here."
                ),
            ),
        ),
        migrations.CreateModel(
            name="IngestionBatch",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False)),
                ("scope", models.CharField(choices=[("agent", "Agent"), ("session", "Session")], max_length=10)),
                ("conversation_id", models.BigIntegerField(blank=True, null=True)),
                ("status", models.CharField(
                    choices=[("pending", "Pending"), ("running", "Running"),
                             ("done", "Done"), ("failed", "Failed")],
                    default="pending", max_length=20,
                )),
                ("total_files", models.PositiveIntegerField(default=0)),
                ("processed_files", models.PositiveIntegerField(default=0)),
                ("failed_files", models.PositiveIntegerField(default=0)),
                ("current_filename", models.CharField(blank=True, max_length=500)),
                ("error_message", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("agent", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=models.deletion.CASCADE,
                    related_name="ingestion_batches",
                    to="agents.agent",
                )),
                ("owner", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=models.deletion.SET_NULL,
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]

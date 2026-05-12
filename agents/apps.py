from django.apps import AppConfig


class AgentsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "agents"

    def ready(self):
        """
        Flip any ingestion batches left in state=running/pending by a
        previous crashed process to failed. Without this, stale batches
        keep the UI's progress poller alive indefinitely.

        Note: we don't gate on RUN_MAIN because that varies by platform
        (on Mac with --noreload the var isn't set). Running the query
        twice on startup is cheap and harmless.
        """
        try:
            from .services import mark_stale_batches_failed
            mark_stale_batches_failed()
        except Exception:
            # During initial migrate the table may not exist yet.
            pass

from __future__ import annotations
import logging
from ingestion.registry import ingest_file
from vectorstore.client import add_chunks, delete_collection
from .models import Conversation, SessionDocument
logger = logging.getLogger(__name__)

def ingest_into_session(conversation: Conversation, uploaded_file, original_name: str) -> SessionDocument:
    coll = conversation.ensure_session_collection()
    doc = SessionDocument.objects.create(conversation=conversation, file=uploaded_file, original_name=original_name)
    try:
        chunks = ingest_file(doc.file.path, source_name=original_name)
        if chunks:
            texts = [c.text for c in chunks]
            metas = [c.metadata for c in chunks]
            added = add_chunks(coll, texts, metas)
            doc.chunks_indexed = added
        doc.ingested = True
        doc.save(update_fields=["ingested", "chunks_indexed"])
    except Exception as exc:
        logger.exception("Session ingestion failed for %s", original_name)
        doc.ingestion_error = str(exc)[:1000]
        doc.save(update_fields=["ingestion_error"])
    return doc

def cleanup_session(conversation: Conversation) -> None:
    if conversation.session_collection:
        delete_collection(conversation.session_collection)
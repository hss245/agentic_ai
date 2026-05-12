from __future__ import annotations
import logging
from django.core.management.base import BaseCommand, CommandError

from agents.models import Agent
from chat.retrieval import expand_query
from vectorstore.client import has_any, query as vs_query, query_many

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Inspect what retrieval returns for a query on a given agent."
    def add_arguments(self, parser):
        parser.add_argument("agent_id", type=int)
        parser.add_argument("query", type=str)
        parser.add_argument("--top-k", type=int, default=None)
        parser.add_argument("--min-score", type=float, default=None)
        parser.add_argument("--no-expand", action="store_true", help = "Skip query expansion; test the raw query only.")

    def handle(self, *args, **opts):
        agent_id = opts["agent_id"]
        query_text = opts["query"]
        top_k = opts["top_k"]
        min_score = opts["min_score"]
        no_expand = opts["no_expand"]
        try:
            agent = Agent.objects.get(pk=agent_id)
        except Agent.DoesNotExist:
            raise CommandError(f"Agent id={agent_id} not found")
        coll = agent.collection_name
        self.stdout.write(self.style.MIGRATE_HEADING(f"\n=== Agent: {agent.name}  (collection={coll}) ==="))
        if not has_any(coll):
            self.stdout.write(self.style.ERROR("Collection is EMPTY. Upload and index documents before querying."))
            return
        if no_expand:
            queries = [query_text]
            self.stdout.write("Query expansion: SKIPPED (--no-expand)")
        else:
            self.stdout.write("Expanding query via LLM…")
            queries = expand_query(query_text)
        self.stdout.write(self.style.MIGRATE_LABEL("\nQueries used:"))
        for i, q in enumerate(queries, 1):
            marker = "original" if i == 1 else f"rewrite {i - 1}"
            self.stdout.write(f"  [{marker}] {q}")
        self.stdout.write(self.style.MIGRATE_LABEL("\nPer-query results (top 5 each, all scores incl. below floor):"))
        for q in queries:
            self.stdout.write(f"\n  > {q!r}")
            hits = vs_query(coll, q, top_k=top_k or 5, min_score=-1.0)
            if not hits:
                self.stdout.write("    (no hits)")
                continue
            for rank, h in enumerate(hits[:5], 1):
                md = h.get("metadata") or {}
                loc = _loc(md)
                preview = (h["text"] or "")[:140].replace("\n", " ")
                self.stdout.write(
                    f"    {rank:>2}. score={h['score']:.3f}  "
                    f"{md.get('source', '?')}{loc}"
                )
                self.stdout.write(f"        {preview}…")
        self.stdout.write(self.style.MIGRATE_LABEL("\nUnioned multi-query result (this is what the model sees):"))
        unioned = query_many(coll, queries, top_k=top_k, min_score=min_score)
        if not unioned:
            self.stdout.write(self.style.WARNING("  NOTHING CLEARED THE SCORE FLOOR."))
            self.stdout.write("  → Try lowering RAG_MIN_SCORE in .env (current default 0.05)")
            self.stdout.write("  → Or re-run with --min-score -1.0 to see everything")
            return
        for rank, h in enumerate(unioned, 1):
            md = h.get("metadata") or {}
            loc = _loc(md)
            preview = (h["text"] or "")[:200].replace("\n", " ")
            self.stdout.write(
                f"  {rank:>2}. score={h['score']:.3f}  "
                f"{md.get('source', '?')}{loc}"
            )
            self.stdout.write(f"      {preview}…")

        self.stdout.write(self.style.SUCCESS(f"\n✓ {len(unioned)} chunk(s) would be sent to the LLM.\n"))

def _loc(md):
    bits = []
    for k in ("page", "slide", "row_number", "sheet"):
        if k in md and md[k] not in (None, ""):
            bits.append(f"{k}={md[k]}")
    return (f" [{', '.join(bits)}]" if bits else "")
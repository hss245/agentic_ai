from __future__ import annotations
import json
import logging
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.html import escape
from django.views.decorators.http import require_http_methods
from agents.models import Agent, AgentAssignment
from agents.services import start_session_upload
from .agent_runtime import FALLBACK, run_agent, run_session
from .markdown_utils import render_markdown
from .models import Conversation, Message, SessionDocument
from .orchestrator import FALLBACK_MESSAGE, run_general
from .session_agent import cleanup_session
logger = logging.getLogger(__name__)

def _dashboard_user_required(view):
    def wrapped(request, *a, **kw):
        if not request.user.is_authenticated:
            return redirect("accounts:login")
        if request.user.is_staff:
            return redirect("admin_panel:dashboard")
        return view(request, *a, **kw)
    return wrapped

@_dashboard_user_required
@require_http_methods(["POST"])
def start_agent_chat(request, agent_id: int):
    agent = get_object_or_404(Agent, pk=agent_id)
    if not AgentAssignment.objects.filter(user=request.user, agent=agent).exists():
        return HttpResponseBadRequest("Agent not assigned to you.")
    conv = Conversation.objects.create(user=request.user, kind=Conversation.KIND_AGENT, agent=agent, title=f"Chat with {agent.name}")
    return redirect("chat:conversation", conv_id=conv.pk)

@_dashboard_user_required
@require_http_methods(["POST"])
def start_general_chat(request):
    conv = Conversation.objects.create(user=request.user, kind=Conversation.KIND_GENERAL, title="General chat")
    return redirect("chat:conversation", conv_id=conv.pk)

@_dashboard_user_required
@require_http_methods(["POST"])
def start_session_chat(request):
    conv = Conversation.objects.create(user=request.user, kind=Conversation.KIND_SESSION, title="Session chat")
    conv.ensure_session_collection()
    return redirect("chat:conversation", conv_id=conv.pk)

@_dashboard_user_required
def conversation_view(request, conv_id: int):
    conv = get_object_or_404(Conversation, pk=conv_id, user=request.user)
    raw_msgs = conv.messages.all()
    rendered_msgs = []
    for m in raw_msgs:
        entry = {"role": m.role, "meta": m.meta or {}, "content_raw": m.content}
        if m.role == Message.ROLE_ASSISTANT:
            entry["content_html"] = render_markdown(m.content)
        else:
            entry["content_html"] = escape(m.content).replace("\n", "<br>")
        rendered_msgs.append(entry)
    session_docs = conv.session_documents.all() if conv.kind == Conversation.KIND_SESSION else []
    agent_for_header = conv.agent if conv.kind == Conversation.KIND_AGENT else None
    return render(request, "dashboard/chat.html", {"conversation":  conv, "chat_messages": rendered_msgs, "session_docs":  session_docs, "agent_for_header": agent_for_header})

@_dashboard_user_required
@require_http_methods(["POST"])
def send_message(request, conv_id: int):
    conv = get_object_or_404(Conversation, pk=conv_id, user=request.user)
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        return HttpResponseBadRequest("Invalid JSON")
    text = (payload.get("text") or "").strip()
    if not text:
        return HttpResponseBadRequest("Empty message")
    Message.objects.create(conversation=conv, role=Message.ROLE_USER, content=text)
    meta = {}
    if conv.kind == Conversation.KIND_AGENT:
        if not conv.agent:
            answer_text, citations = FALLBACK, []
        else:
            answer_text, citations = run_agent(conv.agent, text, user=request.user)
        meta = {"citations": citations}
    elif conv.kind == Conversation.KIND_GENERAL:
        result = run_general(request.user, text)
        answer_text = result["answer"] or FALLBACK_MESSAGE
        meta = {"routing": result.get("routing"), "specialists": result.get("specialists"), "validator": result.get("validator")}
    else:
        coll = conv.ensure_session_collection()
        if not conv.session_documents.filter(ingested=True).exists():
            answer_text, citations = ("Please upload at least one document to start a session chat.", [])
        else:
            answer_text, citations = run_session(coll, text)
        meta = {"citations": citations}
    if not answer_text or not answer_text.strip():
        answer_text = FALLBACK
    msg = Message.objects.create(conversation=conv, role=Message.ROLE_ASSISTANT, content=answer_text, meta=meta)
    if not conv.title or conv.title in {"General chat", "Session chat"} or conv.title.startswith("Chat with "):
        if conv.messages.filter(role=Message.ROLE_USER).count() == 1:
            short = text[:60] + ("…" if len(text) > 60 else "")
            conv.title = f"{conv.display_name}: {short}"
            conv.save(update_fields=["title"])
    return JsonResponse({"answer": answer_text, "answer_html": render_markdown(answer_text), "message_id": msg.pk, "meta": meta,})

@_dashboard_user_required
@require_http_methods(["POST"])
def session_upload(request, conv_id: int):
    conv = get_object_or_404(Conversation, pk=conv_id, user=request.user, kind=Conversation.KIND_SESSION,)
    files = request.FILES.getlist("documents")
    if not files:
        return JsonResponse({"ok": False, "error": "no files"}, status=400)
    mode = (request.POST.get("mode") or "balanced").strip().lower()
    if mode not in {"fast", "balanced", "thorough"}:
        mode = "balanced"
    batch = start_session_upload(conv, files, mode=mode)
    return JsonResponse({"ok": True, "batch_id": batch.pk, "total": batch.total_files,})

@_dashboard_user_required
def session_doc_list(request, conv_id: int):
    conv = get_object_or_404(Conversation, pk=conv_id, user=request.user, kind=Conversation.KIND_SESSION)
    docs = conv.session_documents.all()
    return render(request, "dashboard/_session_docs.html", {"session_docs": docs})

@_dashboard_user_required
@require_http_methods(["POST"])
def delete_conversation(request, conv_id: int):
    conv = get_object_or_404(Conversation, pk=conv_id, user=request.user)
    if conv.kind == Conversation.KIND_SESSION:
        cleanup_session(conv)
    conv.delete()
    return redirect("dashboard:home")
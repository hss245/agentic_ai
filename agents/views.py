"""Admin panel views — staff only."""
from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Count
from django.http import JsonResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from . import services
from .forms import AgentForm, DashboardUserForm
from .models import Agent, AgentDocument, AgentUsage, IngestionBatch

User = get_user_model()

VALID_MODES = {"fast", "balanced", "thorough"}


def staff_required(view):
    return login_required(user_passes_test(lambda u: u.is_staff)(view))


def _normalize_mode(raw: str | None) -> str:
    m = (raw or "").strip().lower()
    return m if m in VALID_MODES else "balanced"


# ---------- dashboard overview ----------
@staff_required
def admin_dashboard(request):
    stats = {
        "users":  User.objects.filter(is_staff=False).count(),
        "agents": Agent.objects.count(),
        "docs":   AgentDocument.objects.count(),
        "queries": AgentUsage.objects.count(),
    }
    top_agents = (Agent.objects.annotate(usage_count=Count("usages"))
                  .order_by("-usage_count")[:5])
    return render(request, "admin_panel/dashboard.html", {
        "stats": stats, "top_agents": top_agents,
    })


# ---------- users ----------
@staff_required
def users_list(request):
    q = request.GET.get("q", "").strip()
    qs = User.objects.filter(is_staff=False).order_by("username")
    if q: qs = qs.filter(username__icontains=q)
    return render(request, "admin_panel/users.html", {"users": qs, "q": q})


@staff_required
@require_http_methods(["GET", "POST"])
def user_create(request):
    form = DashboardUserForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        services.create_dashboard_user(
            username=form.cleaned_data["username"],
            password=form.cleaned_data["password"],
            email=form.cleaned_data.get("email") or "",
            display_name=form.cleaned_data.get("display_name") or "",
        )
        messages.success(request, "Dashboard user created.")
        return redirect("admin_panel:users_list")
    return render(request, "admin_panel/user_form.html", {"form": form})


@staff_required
def user_detail(request, user_id: int):
    user = get_object_or_404(User, pk=user_id, is_staff=False)
    assigned_ids = set(user.agent_assignments.values_list("agent_id", flat=True))
    available = Agent.objects.exclude(pk__in=assigned_ids)
    assigned = Agent.objects.filter(pk__in=assigned_ids)
    return render(request, "admin_panel/user_detail.html", {
        "target_user": user, "assigned": assigned, "available": available,
    })


@staff_required
@require_http_methods(["POST"])
def user_assign(request, user_id: int):
    user = get_object_or_404(User, pk=user_id, is_staff=False)
    ids = request.POST.getlist("agent_ids")
    added = services.assign_agents(user, [int(i) for i in ids], assigned_by=request.user)
    messages.success(request, f"{added} agent(s) assigned.")
    return redirect("admin_panel:user_detail", user_id=user.pk)


@staff_required
@require_http_methods(["POST"])
def user_unassign(request, user_id: int):
    user = get_object_or_404(User, pk=user_id, is_staff=False)
    ids = request.POST.getlist("agent_ids")
    removed = services.unassign_agents(user, [int(i) for i in ids])
    messages.success(request, f"{removed} agent(s) removed.")
    return redirect("admin_panel:user_detail", user_id=user.pk)


@staff_required
@require_http_methods(["POST"])
def user_delete(request, user_id: int):
    user = get_object_or_404(User, pk=user_id, is_staff=False)
    services.hard_delete_user(user)
    messages.success(request, "User deleted. Active sessions terminated.")
    return redirect("admin_panel:users_list")


# ---------- agents ----------
@staff_required
def agents_list(request):
    agents = Agent.objects.all().annotate(doc_count=Count("documents"))
    return render(request, "admin_panel/agents.html", {"agents": agents})


@staff_required
@require_http_methods(["GET", "POST"])
def agent_create(request):
    form = AgentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        agent = services.create_agent(
            name=form.cleaned_data["name"],
            product_owner=form.cleaned_data["product_owner"],
            system_prompt=form.cleaned_data.get("system_prompt") or "",
            created_by=request.user,
        )
        files = request.FILES.getlist("documents")
        mode = _normalize_mode(request.POST.get("mode"))
        if files:
            services.start_agent_upload(agent, files, owner=request.user, mode=mode)
            messages.success(
                request,
                f"Agent '{agent.name}' created. Indexing {len(files)} document(s) "
                f"in the background (mode: {mode}).",
            )
        else:
            messages.success(request, f"Agent '{agent.name}' created.")
        return redirect("admin_panel:agent_detail", agent_id=agent.pk)
    return render(request, "admin_panel/agent_form.html", {"form": form})


@staff_required
@require_http_methods(["GET", "POST"])
def agent_edit(request, agent_id: int):
    agent = get_object_or_404(Agent, pk=agent_id)
    form = AgentForm(request.POST or None, instance=agent)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Agent updated.")
        return redirect("admin_panel:agent_detail", agent_id=agent.pk)
    return render(request, "admin_panel/agent_form.html", {"form": form, "agent": agent})


@staff_required
def agent_detail(request, agent_id: int):
    agent = get_object_or_404(Agent, pk=agent_id)
    active_batch = agent.ingestion_batches.exclude(
        status__in=[IngestionBatch.STATUS_DONE, IngestionBatch.STATUS_FAILED]
    ).first()
    return render(request, "admin_panel/agent_detail.html", {
        "agent": agent, "docs": agent.documents.all(),
        "active_batch": active_batch,
    })


@staff_required
@require_http_methods(["POST"])
def agent_upload_docs(request, agent_id: int):
    agent = get_object_or_404(Agent, pk=agent_id)
    files = request.FILES.getlist("documents")
    mode = _normalize_mode(request.POST.get("mode"))
    if not files:
        messages.warning(request, "No files selected.")
        return redirect("admin_panel:agent_detail", agent_id=agent.pk)

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        batch = services.start_agent_upload(agent, files, owner=request.user, mode=mode)
        return JsonResponse({"ok": True, "batch_id": batch.pk,
                             "total": batch.total_files, "mode": mode})

    services.start_agent_upload(agent, files, owner=request.user, mode=mode)
    messages.success(request, f"Queued {len(files)} document(s) for indexing ({mode}).")
    return redirect("admin_panel:agent_detail", agent_id=agent.pk)


@staff_required
@require_http_methods(["POST"])
def agent_remove_doc(request, agent_id: int, doc_id: int):
    agent = get_object_or_404(Agent, pk=agent_id)
    doc = get_object_or_404(AgentDocument, pk=doc_id, agent=agent)
    services.remove_document(doc)
    messages.success(request, "Document removed; agent re-indexing in background.")
    return redirect("admin_panel:agent_detail", agent_id=agent.pk)


@staff_required
@require_http_methods(["POST"])
def agent_delete(request, agent_id: int):
    agent = get_object_or_404(Agent, pk=agent_id)
    services.delete_agent(agent)
    messages.success(request, "Agent deleted.")
    return redirect("admin_panel:agents_list")


# ---------- rankings ----------
@staff_required
def rankings(request):
    ranking = (Agent.objects.annotate(usage_count=Count("usages"))
               .order_by("-usage_count"))
    return render(request, "admin_panel/rankings.html", {"ranking": ranking})


# ---------- progress polling ----------
@login_required
def batch_progress(request, batch_id: int):
    try:
        batch = IngestionBatch.objects.get(pk=batch_id)
    except IngestionBatch.DoesNotExist:
        return JsonResponse({"error": "not found"}, status=404)

    if not request.user.is_staff and batch.owner_id != request.user.pk:
        return JsonResponse({"error": "forbidden"}, status=403)

    return JsonResponse({
        "id":        batch.pk,
        "status":    batch.status,
        "total":     batch.total_files,
        "processed": batch.processed_files,
        "failed":    batch.failed_files,
        "percent":   batch.percent,
        "current":   batch.current_filename,
        "error":     batch.error_message,
        "done":      batch.is_terminal,
    })

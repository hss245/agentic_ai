from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from agents.models import Agent
from chat.models import Conversation

@login_required
def home(request):
    if request.user.is_staff:
        return redirect("admin_panel:dashboard")
    my_agents = Agent.objects.filter(assignments__user=request.user).distinct()
    history = Conversation.objects.filter(user=request.user)
    return render(request, "dashboard/home.html", {"my_agents": my_agents, "history": history})
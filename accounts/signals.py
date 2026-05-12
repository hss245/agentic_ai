import json
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.db.models.signals import post_save, pre_delete, pre_save
from django.dispatch import receiver
from django.utils import timezone
from .models import Profile

User = get_user_model()

@receiver(post_save, sender=User)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)

def _purge_user_sessions(user_id: int) -> int:
    removed = 0
    for session in Session.objects.filter(expire_date__gte=timezone.now()):
        try:
            data = session.get_decoded()
        except Exception:
            continue
        if str(data.get("_auth_user_id", "")) == str(user_id):
            session.delete()
            removed += 1
    return removed

@receiver(pre_delete, sender=User)
def kick_deleted_user(sender, instance, **kwargs):
    _purge_user_sessions(instance.pk)

@receiver(pre_save, sender=User)
def kick_deactivated_user(sender, instance, **kwargs):
    if not instance.pk:
        return
    try:
        old = User.objects.get(pk=instance.pk)
    except User.DoesNotExist:
        return
    if old.is_active and not instance.is_active:
        _purge_user_sessions(instance.pk)
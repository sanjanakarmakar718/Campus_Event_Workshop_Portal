from .models import Notification


def role_context(request):
    """Expose user role, coordinator status, and unread notification count."""
    user = request.user
    is_coord = False
    user_role = None
    unread_notifications_count = 0

    if user.is_authenticated:
        profile = getattr(user, 'profile', None)
        if user.is_superuser or (profile and profile.role == 'coordinator'):
            is_coord = True
            user_role = 'coordinator'
        else:
            user_role = 'student'
            unread_notifications_count = Notification.objects.filter(
                user=user, is_read=False
            ).count()

    return {
        'is_coordinator': is_coord,
        'user_role': user_role,
        'unread_notifications_count': unread_notifications_count,
    }

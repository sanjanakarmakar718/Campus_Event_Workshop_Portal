def role_context(request):
    """Expose user role and coordinator status to all templates."""
    user = request.user
    is_coord = False
    user_role = None

    if user.is_authenticated:
        profile = getattr(user, 'profile', None)
        if user.is_superuser or (profile and profile.role == 'coordinator'):
            is_coord = True
            user_role = 'coordinator'
        else:
            user_role = 'student'

    return {
        'is_coordinator': is_coord,
        'user_role': user_role,
    }

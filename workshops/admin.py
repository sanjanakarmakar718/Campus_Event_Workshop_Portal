from django.contrib import admin

from .models import Profile, Workshop, WorkshopProposal


@admin.register(Workshop)
class WorkshopAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'speaker_name',
        'session_date',
        'duration_hours',
        'venue',
        'seat_limit',
        'created_by',
    )
    list_filter = ('session_date', 'venue')
    search_fields = ('title', 'speaker_name', 'venue')


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'profile_image')
    list_filter = ('role',)


@admin.register(WorkshopProposal)
class WorkshopProposalAdmin(admin.ModelAdmin):
    list_display = ('title', 'speaker_name', 'session_date', 'contact_email', 'submitted_at')
    search_fields = ('title', 'speaker_name', 'contact_email')

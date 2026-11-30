from django.conf import settings
from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class Workshop(models.Model):
    """Represents a campus event or workshop session."""

    title = models.CharField(max_length=200)
    speaker_name = models.CharField(max_length=150)
    session_date = models.DateField()
    duration_hours = models.PositiveIntegerField(default=2)
    venue = models.CharField(max_length=200)
    seat_limit = models.PositiveIntegerField()
    description = models.TextField()
    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='workshops'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['session_date', '-created_at']

    def __str__(self):
        return f'{self.title} ({self.session_date})'

    @property
    def is_upcoming(self):
        return self.session_date >= timezone.localdate()


class Profile(models.Model):
    """Stores a user's role and profile image."""

    ROLE_STUDENT = 'student'
    ROLE_COORDINATOR = 'coordinator'
    ROLE_CHOICES = [
        (ROLE_STUDENT, 'Student'),
        (ROLE_COORDINATOR, 'Coordinator'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE)
    role = models.CharField(
        max_length=20, choices=ROLE_CHOICES, default=ROLE_STUDENT
    )
    profile_image = models.ImageField(
        upload_to='profile_images/', blank=True, null=True
    )

    def __str__(self):
        return f'{self.user.username} ({self.get_role_display()})'


class WorkshopProposal(models.Model):
    """Stores workshop proposals submitted by participants."""

    title = models.CharField(max_length=200)
    speaker_name = models.CharField(max_length=150)
    session_date = models.DateField()
    venue = models.CharField(max_length=200)
    seat_limit = models.PositiveIntegerField()
    description = models.TextField()
    contact_email = models.EmailField()
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='submitted_proposals',
        null=True,
        blank=True,
    )
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-submitted_at']

    def __str__(self):
        return f'Proposal: {self.title}'


class Notification(models.Model):
    """Stores in-app notifications for students."""

    TYPE_ACCEPTED = 'proposal_accepted'
    TYPE_REJECTED = 'proposal_rejected'
    TYPE_CHOICES = [
        (TYPE_ACCEPTED, 'Proposal Accepted'),
        (TYPE_REJECTED, 'Proposal Rejected'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    message = models.TextField()
    notification_type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Notification for {self.user.username} ({self.notification_type})'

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
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-submitted_at']

    def __str__(self):
        return f'Proposal: {self.title}'

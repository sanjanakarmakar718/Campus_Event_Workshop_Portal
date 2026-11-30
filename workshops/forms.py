import os

from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Profile, Workshop, WorkshopProposal

ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
MAX_IMAGE_SIZE_BYTES = 2 * 1024 * 1024  # 2 MB


def validate_image_file(image):
    """Validate allowed image extension and maximum 2 MB file size."""
    if not image:
        return image
    ext = os.path.splitext(image.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            'Unsupported image format. Allowed formats: JPG, JPEG, PNG, WEBP.'
        )
    if image.size > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError('Image file size must be 2 MB or less.')
    return image


class WorkshopForm(forms.ModelForm):
    """ModelForm for creating and updating workshops."""

    class Meta:
        model = Workshop
        fields = [
            'title',
            'speaker_name',
            'session_date',
            'duration_hours',
            'venue',
            'seat_limit',
            'description',
        ]
        widgets = {
            'title': forms.TextInput(attrs={'required': True}),
            'speaker_name': forms.TextInput(attrs={'required': True}),
            'session_date': forms.DateInput(attrs={'type': 'date', 'required': True}),
            'duration_hours': forms.NumberInput(
                attrs={'min': 1, 'max': 12, 'required': True}
            ),
            'venue': forms.TextInput(attrs={'required': True}),
            'seat_limit': forms.NumberInput(attrs={'min': 1, 'required': True}),
            'description': forms.Textarea(attrs={'rows': 4, 'required': True}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['session_date'].widget.attrs['min'] = (
            timezone.localdate().isoformat()
        )

    def clean_title(self):
        title = self.cleaned_data.get('title', '').strip()
        if not title:
            raise ValidationError('Workshop title is required.')
        return title

    def clean_speaker_name(self):
        speaker = self.cleaned_data.get('speaker_name', '').strip()
        if not speaker:
            raise ValidationError('Speaker name is required.')
        return speaker

    def clean_venue(self):
        venue = self.cleaned_data.get('venue', '').strip()
        if not venue:
            raise ValidationError('Venue is required.')
        return venue

    def clean_seat_limit(self):
        seat_limit = self.cleaned_data.get('seat_limit')
        if seat_limit is None or seat_limit <= 0:
            raise ValidationError('Seat limit must be a positive number.')
        return seat_limit

    def clean_duration_hours(self):
        duration = self.cleaned_data.get('duration_hours')
        if duration is None or duration < 1 or duration > 12:
            raise ValidationError('Duration must be between 1 and 12 hours.')
        return duration

    def clean_session_date(self):
        session_date = self.cleaned_data.get('session_date')
        if session_date and session_date < timezone.localdate():
            raise ValidationError(
                'Session date cannot be in the past. Please choose today or a future date.'
            )
        return session_date


class RoleLoginForm(forms.Form):
    """Login form with role selection (Student or Coordinator)."""

    ROLE_CHOICES = [
        ('student', 'Student'),
        ('coordinator', 'Coordinator (Admin)'),
    ]

    role = forms.ChoiceField(
        label='Who are you?',
        choices=ROLE_CHOICES,
        widget=forms.RadioSelect,
        initial='student',
    )
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'required': True, 'placeholder': 'Enter username'}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'required': True, 'placeholder': 'Enter password'}),
    )


class SignUpForm(forms.Form):
    """User registration form with profile image upload."""

    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'required': True}),
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'required': True}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'required': True}),
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'required': True}),
    )
    profile_image = forms.ImageField(required=False)

    def clean_username(self):
        username = self.cleaned_data.get('username', '').strip()
        if User.objects.filter(username=username).exists():
            raise ValidationError('This username is already taken.')
        return username

    def clean_profile_image(self):
        return validate_image_file(self.cleaned_data.get('profile_image'))

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')
        if password and confirm_password and password != confirm_password:
            self.add_error('confirm_password', 'Passwords do not match.')
        return cleaned_data


class ProfileImageForm(forms.ModelForm):
    """Form to upload or replace a user's profile image."""

    class Meta:
        model = Profile
        fields = ['profile_image']

    def clean_profile_image(self):
        image = self.cleaned_data.get('profile_image')
        if not image:
            raise ValidationError('Please select an image file.')
        return validate_image_file(image)


class WorkshopProposalForm(forms.ModelForm):
    """ModelForm for participant workshop proposals."""

    class Meta:
        model = WorkshopProposal
        fields = [
            'title',
            'speaker_name',
            'session_date',
            'venue',
            'seat_limit',
            'description',
            'contact_email',
        ]
        widgets = {
            'title': forms.TextInput(attrs={'required': True}),
            'speaker_name': forms.TextInput(attrs={'required': True}),
            'session_date': forms.DateInput(attrs={'type': 'date', 'required': True}),
            'venue': forms.TextInput(attrs={'required': True}),
            'seat_limit': forms.NumberInput(attrs={'min': 1, 'required': True}),
            'description': forms.Textarea(attrs={'rows': 4, 'required': True}),
            'contact_email': forms.EmailInput(attrs={'required': True}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['session_date'].widget.attrs['min'] = (
            timezone.localdate().isoformat()
        )

    def clean_seat_limit(self):
        seat_limit = self.cleaned_data.get('seat_limit')
        if seat_limit is None or seat_limit <= 0:
            raise ValidationError('Seat limit must be a positive number.')
        return seat_limit

    def clean_session_date(self):
        session_date = self.cleaned_data.get('session_date')
        if session_date and session_date < timezone.localdate():
            raise ValidationError('Proposed session date cannot be in the past.')
        return session_date

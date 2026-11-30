from functools import wraps

from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import (
    ProfileImageForm,
    RoleLoginForm,
    SignUpForm,
    WorkshopForm,
    WorkshopProposalForm,
)
from .models import Profile, Workshop, WorkshopProposal


def is_coordinator(user):
    """Return True if the user is a verified Coordinator or superuser."""
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    profile, _ = Profile.objects.get_or_create(user=user)
    return profile.role == Profile.ROLE_COORDINATOR


def coordinator_required(view_func):
    """Allow access only to authenticated coordinators; show 403 page otherwise."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if not is_coordinator(request.user):
            return render(request, 'workshops/access_denied.html', status=403)
        return view_func(request, *args, **kwargs)

    return _wrapped


def home(request):
    """Render the home page with upcoming/recent workshops."""
    if is_coordinator(request.user):
        return redirect('coordinator_dashboard')
    workshops = Workshop.objects.all()[:6]
    return render(
        request,
        'workshops/home.html',
        {
            'workshops': workshops,
            'total_workshops': Workshop.objects.count(),
        },
    )


def workshop_list(request):
    """Display paginated list of workshops (5 per page)."""
    all_workshops = Workshop.objects.all()
    paginator = Paginator(all_workshops, 5)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    return render(
        request,
        'workshops/workshop_list.html',
        {'page_obj': page_obj},
    )


def workshop_detail(request, pk):
    """Display details for a single workshop."""
    workshop = get_object_or_404(Workshop, pk=pk)
    return render(
        request,
        'workshops/workshop_detail.html',
        {'workshop': workshop},
    )


@coordinator_required
def coordinator_dashboard(request):
    """Simple dashboard for the coordinator."""
    today = timezone.localdate()
    total_workshops = Workshop.objects.count()
    upcoming_workshops = Workshop.objects.filter(session_date__gte=today).count()
    completed_workshops = Workshop.objects.filter(session_date__lt=today).count()
    total_proposals = WorkshopProposal.objects.count()
    return render(
        request,
        'workshops/coordinator_dashboard.html',
        {
            'total_workshops': total_workshops,
            'upcoming_workshops': upcoming_workshops,
            'completed_workshops': completed_workshops,
            'total_proposals': total_proposals,
        },
    )


@coordinator_required
def workshop_create(request):
    """Create a new workshop (coordinator only)."""
    today = timezone.localdate().isoformat()
    if request.method == 'POST':
        form = WorkshopForm(request.POST)
        if form.is_valid():
            workshop = form.save(commit=False)
            workshop.created_by = request.user
            workshop.save()
            messages.success(request, 'Workshop created successfully.')
            return redirect('workshop_detail', pk=workshop.pk)
    else:
        form = WorkshopForm()
    return render(
        request,
        'workshops/workshop_form.html',
        {'form': form, 'action': 'Create Workshop', 'today': today},
    )


@coordinator_required
def workshop_update(request, pk):
    """Edit an existing workshop (coordinator only)."""
    workshop = get_object_or_404(Workshop, pk=pk)
    today = timezone.localdate().isoformat()
    if request.method == 'POST':
        form = WorkshopForm(request.POST, instance=workshop)
        if form.is_valid():
            form.save()
            messages.success(request, 'Workshop updated successfully.')
            return redirect('workshop_detail', pk=workshop.pk)
    else:
        form = WorkshopForm(instance=workshop)
    return render(
        request,
        'workshops/workshop_form.html',
        {'form': form, 'action': 'Edit Workshop', 'workshop': workshop, 'today': today},
    )


@coordinator_required
def workshop_delete(request, pk):
    """Confirm and delete a workshop (coordinator only)."""
    workshop = get_object_or_404(Workshop, pk=pk)
    if request.method == 'POST':
        workshop.delete()
        messages.success(request, 'Workshop deleted successfully.')
        return redirect('workshop_list')

    return render(
        request,
        'workshops/workshop_confirm_delete.html',
        {'workshop': workshop},
    )


def login_view(request):
    """Authenticate user with server-side role verification."""
    if request.user.is_authenticated:
        if is_coordinator(request.user):
            return redirect('coordinator_dashboard')
        return redirect('home')

    if request.method == 'POST':
        form = RoleLoginForm(request.POST)
        if form.is_valid():
            selected_role = form.cleaned_data['role']
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user = authenticate(request, username=username, password=password)

            if user is None:
                form.add_error(None, 'Invalid username or password.')
            elif selected_role == Profile.ROLE_COORDINATOR:
                if not is_coordinator(user):
                    form.add_error(
                        None,
                        'Access denied: you are not authorized to log in as Coordinator.',
                    )
                else:
                    login(request, user)
                    messages.success(request, 'Welcome back, Coordinator!')
                    return redirect('coordinator_dashboard')
            else:
                if is_coordinator(user):
                    form.add_error(
                        None,
                        'Please select Coordinator (Admin) to log in with this account.',
                    )
                else:
                    login(request, user)
                    messages.success(request, f'Welcome, {user.username}!')
                    return redirect('home')
    else:
        form = RoleLoginForm()

    return render(request, 'workshops/login.html', {'form': form})


def signup_view(request):
    """Register a new student user with optional profile image."""
    if request.user.is_authenticated:
        return redirect('profile')

    if request.method == 'POST':
        form = SignUpForm(request.POST, request.FILES)
        if form.is_valid():
            user = User.objects.create_user(
                username=form.cleaned_data['username'],
                email=form.cleaned_data['email'],
                password=form.cleaned_data['password'],
            )
            Profile.objects.create(
                user=user,
                role=Profile.ROLE_STUDENT,
                profile_image=form.cleaned_data.get('profile_image'),
            )
            login(request, user)
            messages.success(request, 'Student account created successfully!')
            return redirect('profile')
    else:
        form = SignUpForm()

    return render(request, 'workshops/signup.html', {'form': form})


@login_required
def profile_view(request):
    """Display user profile and allow uploading/replacing profile image."""
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = ProfileImageForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile image updated successfully.')
            return redirect('profile')
    else:
        form = ProfileImageForm(instance=profile)

    user_workshops = Workshop.objects.filter(created_by=request.user)
    return render(
        request,
        'workshops/profile.html',
        {
            'profile': profile,
            'form': form,
            'user_workshops': user_workshops,
        },
    )


def proposal_create(request):
    """Allow participants/students to submit a workshop proposal."""
    today = timezone.localdate().isoformat()
    if request.method == 'POST':
        form = WorkshopProposalForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request, 'Your workshop proposal has been submitted successfully!'
            )
            return redirect('proposal_create')
    else:
        form = WorkshopProposalForm()

    return render(
        request,
        'workshops/proposal_form.html',
        {'form': form, 'today': today},
    )


@coordinator_required
def proposal_list(request):
    """Allow the coordinator to view all submitted workshop proposals."""
    proposals = WorkshopProposal.objects.all()
    return render(
        request,
        'workshops/proposal_list.html',
        {'proposals': proposals},
    )

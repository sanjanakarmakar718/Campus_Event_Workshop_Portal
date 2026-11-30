from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render

from .forms import (
    ProfileImageForm,
    SignUpForm,
    WorkshopForm,
    WorkshopProposalForm,
)
from .models import Profile, Workshop


def home(request):
    """Render the home page with upcoming/recent workshops."""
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


@login_required
def workshop_create(request):
    """Create a new workshop."""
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
        {'form': form, 'action': 'Create Workshop'},
    )


@login_required
def workshop_update(request, pk):
    """Edit an existing workshop (creator or superuser only)."""
    workshop = get_object_or_404(Workshop, pk=pk)
    if workshop.created_by != request.user and not request.user.is_superuser:
        return HttpResponseForbidden('You are not authorized to edit this workshop.')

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
        {'form': form, 'action': 'Edit Workshop', 'workshop': workshop},
    )


@login_required
def workshop_delete(request, pk):
    """Confirm and delete a workshop (creator or superuser only)."""
    workshop = get_object_or_404(Workshop, pk=pk)
    if workshop.created_by != request.user and not request.user.is_superuser:
        return HttpResponseForbidden('You are not authorized to delete this workshop.')

    if request.method == 'POST':
        workshop.delete()
        messages.success(request, 'Workshop deleted successfully.')
        return redirect('workshop_list')

    return render(
        request,
        'workshops/workshop_confirm_delete.html',
        {'workshop': workshop},
    )


def signup_view(request):
    """Register a new user with optional profile image."""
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
                profile_image=form.cleaned_data.get('profile_image'),
            )
            login(request, user)
            messages.success(request, 'Account created successfully.')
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
    """Allow participants to submit a workshop proposal."""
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
        {'form': form},
    )

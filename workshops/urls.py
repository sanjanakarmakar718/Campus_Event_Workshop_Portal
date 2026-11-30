from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('workshops/', views.workshop_list, name='workshop_list'),
    path('workshops/create/', views.workshop_create, name='workshop_create'),
    path('workshops/<int:pk>/', views.workshop_detail, name='workshop_detail'),
    path('workshops/<int:pk>/edit/', views.workshop_update, name='workshop_update'),
    path('workshops/<int:pk>/delete/', views.workshop_delete, name='workshop_delete'),
    path('proposals/submit/', views.proposal_create, name='proposal_create'),
    path('signup/', views.signup_view, name='signup'),
    path(
        'login/',
        auth_views.LoginView.as_view(template_name='workshops/login.html'),
        name='login',
    ),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('profile/', views.profile_view, name='profile'),
]

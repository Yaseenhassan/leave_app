from django.urls import path
from django.contrib.auth.views import LoginView, LogoutView
from . import views

urlpatterns = [
    # Authentication
    path('login/', LoginView.as_view(template_name='login.html'), name='login'),
    path('logout/', LogoutView.as_view(next_page='login'), name='logout'),
    
    # Dashboard redirect
    path('dashboard/', views.dashboard_redirect, name='dashboard'),
    
    # Dashboards
    path('teacher/dashboard/', views.teacher_dashboard, name='teacher_dashboard'),
    path('hod/dashboard/', views.hod_dashboard, name='hod_dashboard'),
    path('nts/dashboard/', views.nts_dashboard, name='nts_dashboard'),
    path('superintendent/dashboard/', views.superintendent_dashboard, name='superintendent_dashboard'),
    path('principal/dashboard/', views.principal_dashboard, name='principal_dashboard'),
    path('teaching-admin/', views.teaching_admin_dashboard, name='teaching_admin_dashboard'),
    path('non-teaching-admin/', views.non_teaching_admin_dashboard, name='non_teaching_admin_dashboard'),
    path('upload-users/', views.upload_users, name='upload_users'),
    path('download-template/', views.download_template, name='download_template'),
    path('download-upload-report/', views.download_upload_report, name='download_upload_report'),
    
    
    
    # Profile
    path('profile/', views.profile_view, name='profile'),
    
    # Excel Upload (to be implemented)
    path('upload-users/', views.upload_users, name='upload_users'),
]
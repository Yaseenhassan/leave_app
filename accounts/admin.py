# accounts/admin.py - FIXED VERSION
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Department
from django import forms
from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from django.contrib import messages
from django.http import HttpResponseRedirect
from django.urls import path, reverse
from django.shortcuts import render
from datetime import date
import logging

logger = logging.getLogger(__name__)

class CustomUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'email', 'name', 'pen_number', 'designation', 
                  'department', 'phone', 'staff_type')

class CustomUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = '__all__'

class CustomUserAdmin(UserAdmin):
    form = CustomUserChangeForm
    add_form = CustomUserCreationForm
    
    # Fields to display in list view
    list_display = ('username', 'email', 'name', 'pen_number', 'designation', 
                    'department', 'staff_type', 'dashboard_total_display',
                    'is_hod', 'is_superintendent', 'is_principal', 
                    'is_teaching_admin', 'is_non_teaching_admin', 
                    'is_active', 'is_staff')
    
    # Fields to filter by in admin
    list_filter = ('staff_type', 'is_hod', 'is_superintendent', 'is_principal', 
                   'is_teaching_admin', 'is_non_teaching_admin', 'department', 
                   'is_active', 'is_staff')
    
    # Search fields
    search_fields = ('username', 'name', 'email', 'pen_number', 'phone')
    
    # Ordering
    ordering = ('name',)
    
    # ============= ADMIN ACTIONS =============
    actions = ['activate_users', 'deactivate_users', 'reset_selected_dashboards']  
    
    def activate_users(self, request, queryset):
        """Bulk action to activate users"""
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} users activated.")
    activate_users.short_description = "Activate selected users"
    
    def deactivate_users(self, request, queryset):
        """Bulk action to deactivate users"""
        updated = queryset.update(is_active=False)
        self.message_user(request, f"{updated} users deactivated.")
    deactivate_users.short_description = "Deactivate selected users"
    
    # ============= FIXED: RESET DASHBOARD TOTALS ACTION =============
    def reset_selected_dashboards(self, request, queryset):
        """
        Reset dashboard totals for selected users.
        Sets yearly leave counts to zero for the selected users.
        """
        reset_count = 0
        
        for user in queryset:
            # Reset all tracking fields
            user.dashboard_total_days = 0.00
            user.total_days_taken_current_year = 0.00
            user.yearly_reset_date = date.today()
            user.save(update_fields=[
                'dashboard_total_days', 
                'total_days_taken_current_year',
                'yearly_reset_date'
            ])
            reset_count += 1
        
        # Log to console for debugging (optional)
        print(f"[DEBUG] Reset dashboard totals for {reset_count} users")
        
        # Show success message
        self.message_user(
            request, 
            f"✅ Successfully reset dashboard totals for {reset_count} user(s)!", 
            messages.SUCCESS
        )
    reset_selected_dashboards.short_description = "🔄 Reset dashboard totals"
    
    # ============= CUSTOM VIEW FOR RESETTING ALL DASHBOARDS =============
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                'reset-all-dashboards/',
                self.admin_site.admin_view(self.reset_all_dashboards_view),
                name='reset_all_dashboards',
            ),
        ]
        return custom_urls + urls
    
    def reset_all_dashboards_view(self, request):
        """
        Single-click reset for ALL user dashboards
        """
        if request.method == 'POST':
            if request.POST.get('confirm') == 'yes':
                try:
                    # Get all active users
                    users = User.objects.filter(is_active=True)
                    total_users = users.count()
                    
                    # Reset dashboard totals to zero
                    updated = users.update(
                        dashboard_total_days=0.00,
                        total_days_taken_current_year=0.00,
                        yearly_reset_date=date.today()
                    )
                    
                    # Log the action
                    logger.info(
                        f"Yearly reset by {request.user.username} - "
                        f"Reset {updated} users on {date.today()}"
                    )
                    
                    # Send success message
                    self.message_user(
                        request,
                        f"✅ Successfully reset ALL dashboard totals! {updated} users affected.",
                        messages.SUCCESS
                    )
                    
                    return HttpResponseRedirect(reverse('admin:accounts_user_changelist'))
                    
                except Exception as e:
                    self.message_user(
                        request,
                        f"❌ Error: {str(e)}",
                        messages.ERROR
                    )
            
            else:
                # User cancelled
                return HttpResponseRedirect(reverse('admin:accounts_user_changelist'))
        
        # GET request - show confirmation page
        context = {
            **self.admin_site.each_context(request),
            'title': 'Reset ALL Dashboard Totals',
            'user_count': User.objects.filter(is_active=True).count(),
            'current_year': date.today().year,
            'opts': self.model._meta,
        }
        
        return render(
            request,
            'admin/reset_all_dashboards.html',
            context
        )
    
    # ============= CUSTOM DISPLAY METHOD =============
    def dashboard_total_display(self, obj):
        """Custom display for dashboard total days"""
        if obj.dashboard_total_days:
            return f"{obj.dashboard_total_days} days"
        return "0 days"
    dashboard_total_display.short_description = "Dashboard Total"
    dashboard_total_display.admin_order_field = 'dashboard_total_days'
    
    # ============= FIELDSETS =============
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Personal Info', {'fields': ('name', 'email', 'phone', 'pen_number')}),
        ('Professional Info', {'fields': ('designation', 'department', 'staff_type')}),
        ('Yearly Leave Tracking', {
            'fields': ('dashboard_total_days', 'total_days_taken_current_year', 'yearly_reset_date'),
            'classes': ('collapse',),
            'description': 'Auto-updated when leaves are approved. Reset yearly on Jan 1.'
        }),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser',
                                   'groups', 'user_permissions')}),
        ('Role Permissions', {'fields': ('is_hod', 'is_superintendent', 'is_principal',
                                        'is_teaching_admin', 'is_non_teaching_admin')}),
    )
    
    # Fieldsets for adding new user
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'password1', 'password2'),
        }),
        ('Personal Info', {
            'fields': ('name', 'email', 'phone', 'pen_number'),
        }),
        ('Professional Info', {
            'fields': ('designation', 'department', 'staff_type'),
        }),
        ('Yearly Leave Tracking', {
            'fields': ('dashboard_total_days', 'total_days_taken_current_year', 'yearly_reset_date'),
            'classes': ('collapse',),
            'description': 'Set to 0 by default. Will auto-update.'
        }),
        ('Role Permissions', {
            'fields': ('is_hod', 'is_superintendent', 'is_principal',
                      'is_teaching_admin', 'is_non_teaching_admin'),
            'description': 'Note: There should be only one Teaching Admin and one Non-Teaching Admin'
        }),
        ('Permissions', {
            'fields': ('is_active', 'is_staff', 'is_superuser'),
        }),
    )
    
    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        
        # Add help text for admin roles
        if 'is_teaching_admin' in form.base_fields:
            form.base_fields['is_teaching_admin'].help_text = (
                "Can view teaching staff leaves and mark as registered. "
                "There should be only ONE Teaching Admin in the system."
            )
        
        if 'is_non_teaching_admin' in form.base_fields:
            form.base_fields['is_non_teaching_admin'].help_text = (
                "Can view non-teaching staff leaves and mark as registered. "
                "There should be only ONE Non-Teaching Admin in the system."
            )
        
        # Add help text for other roles
        if 'is_hod' in form.base_fields:
            form.base_fields['is_hod'].help_text = "Can approve leaves for their department"
        if 'is_superintendent' in form.base_fields:
            form.base_fields['is_superintendent'].help_text = "Can approve non-teaching staff leaves"
        if 'is_principal' in form.base_fields:
            form.base_fields['is_principal'].help_text = "Final authority for all leave approvals"
        
        # Add help text for yearly tracking fields
        if 'dashboard_total_days' in form.base_fields:
            form.base_fields['dashboard_total_days'].help_text = (
                "Total days displayed on user dashboard. Reset yearly on Jan 1."
            )
        if 'total_days_taken_current_year' in form.base_fields:
            form.base_fields['total_days_taken_current_year'].help_text = (
                "Actual total leave days taken in current year. Auto-calculated."
            )
        if 'yearly_reset_date' in form.base_fields:
            form.base_fields['yearly_reset_date'].help_text = (
                "Date when yearly leaves were last reset. Set automatically."
            )
        
        return form
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                'bulk-upload/',
                self.admin_site.admin_view(self.bulk_upload_view),
                name='bulk_upload',
            ),
        ]
        return custom_urls + urls
    
    def bulk_upload_view(self, request):
        """Admin view for bulk upload"""
        from .views import upload_users
        return upload_users(request)

# Register the models
admin.site.register(User, CustomUserAdmin)
admin.site.register(Department)
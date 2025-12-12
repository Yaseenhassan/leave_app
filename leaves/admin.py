# leaves/admin.py
from django.contrib import admin
from .models import LeaveType, LeaveApplication

class LeaveTypeAdmin(admin.ModelAdmin):
    list_display = ('name', 'requires_document', 'is_active', 'created_by', 'created_at')
    list_filter = ('is_active', 'requires_document')
    search_fields = ('name',)
    list_editable = ('is_active', 'requires_document')

class LeaveApplicationAdmin(admin.ModelAdmin):
    list_display = ('id', 'get_applicant_name', 'get_leave_type', 'start_date', 'end_date', 
                    'total_days', 'get_status', 'get_current_approver', 'applied_date')
    list_filter = ('status', 'current_approver', 'leave_type')
    search_fields = ('applicant__name', 'applicant__pen_number', 'reason')
    readonly_fields = ('applied_date', 'updated_date')
    date_hierarchy = 'applied_date'
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('applicant', 'leave_type', 'reason', 'document')
        }),
        ('Date Information', {
            'fields': ('start_date', 'end_date', 'start_session', 'end_session', 'total_days')
        }),
        ('Approval Status', {
            'fields': ('status', 'current_approver', 'rejection_reason')
        }),
        ('Approval Tracking', {
            'fields': ('approved_by_hod', 'approval_date_hod',
                      'approved_by_superintendent', 'approval_date_superintendent',
                      'approved_by_principal', 'approval_date_principal'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('applied_date', 'updated_date'),
            'classes': ('collapse',)
        }),
    )
    
    # Custom methods for display
    def get_applicant_name(self, obj):
        return obj.applicant.name if obj.applicant else "Unknown"
    get_applicant_name.short_description = 'Applicant'
    get_applicant_name.admin_order_field = 'applicant__name'
    
    def get_leave_type(self, obj):
        return obj.leave_type.name if obj.leave_type else "Unknown"
    get_leave_type.short_description = 'Leave Type'
    get_leave_type.admin_order_field = 'leave_type__name'
    
    def get_status(self, obj):
        return obj.get_status_display()
    get_status.short_description = 'Status'
    get_status.admin_order_field = 'status'
    
    def get_current_approver(self, obj):
        if obj.current_approver:
            return dict(obj.APPROVER_CHOICES).get(obj.current_approver, obj.current_approver)
        return "None"
    get_current_approver.short_description = 'Current Approver'
    get_current_approver.admin_order_field = 'current_approver'
    
    def save_model(self, request, obj, form, change):
        # Auto-set timestamps if not set
        if not obj.applied_date:
            obj.applied_date = timezone.now()
        obj.updated_date = timezone.now()
        super().save_model(request, obj, form, change)

admin.site.register(LeaveType, LeaveTypeAdmin)
admin.site.register(LeaveApplication, LeaveApplicationAdmin)
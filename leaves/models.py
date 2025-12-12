# leaves/models.py
from django.db import models
from django.utils import timezone
from accounts.models import User
from datetime import timedelta
import calendar
from django.db.models.signals import post_save
from django.dispatch import receiver
from datetime import date


class LeaveType(models.Model):
    name = models.CharField(max_length=100, unique=True)
    requires_document = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(default=timezone.now)
    
    def __str__(self):
        return self.name
    
    class Meta:
        ordering = ['name']

class LeaveApplication(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
    ]
    
    SESSION_CHOICES = [
        ('FN', 'Forenoon'),
        ('AN', 'Afternoon'),
    ]
    
    APPROVER_CHOICES = [
        ('hod', 'HOD'),
        ('superintendent', 'Superintendent'),
        ('principal', 'Principal'),
    ]
    
    # Basic Information
    applicant = models.ForeignKey(User, on_delete=models.CASCADE, related_name='leave_applications')
    leave_type = models.ForeignKey(LeaveType, on_delete=models.CASCADE)
    
    # Date Information
    start_date = models.DateField()
    end_date = models.DateField()
    start_session = models.CharField(max_length=2, choices=SESSION_CHOICES, default='FN')
    end_session = models.CharField(max_length=2, choices=SESSION_CHOICES, default='FN')
    total_days = models.FloatField(default=1.0)
    
    # Application Details
    reason = models.TextField(blank=True,null=True)
    document = models.FileField(upload_to='leave_documents/', null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    current_approver = models.CharField(max_length=20, choices=APPROVER_CHOICES, null=True, blank=True)
    rejection_reason = models.TextField(blank=True,null=True)
    
    # Approval Tracking
    approved_by_hod = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='hod_approved')
    approved_by_superintendent = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='superintendent_approved')
    approved_by_principal = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='principal_approved')
    
    approval_date_hod = models.DateTimeField(null=True, blank=True)
    approval_date_superintendent = models.DateTimeField(null=True, blank=True)
    approval_date_principal = models.DateTimeField(null=True, blank=True)
    
    # Timestamps
    applied_date = models.DateTimeField(default=timezone.now)
    updated_date = models.DateTimeField(auto_now=True)
    
    added_to_register = models.BooleanField(default=False, verbose_name="Added to Register")

    num_days = models.DecimalField(max_digits=4, decimal_places=1, default=0,verbose_name="Total Leave Days")

    def __str__(self):
        return f"{self.applicant.name} - {self.leave_type.name} ({self.start_date} to {self.end_date})"
    
    def can_cancel(self):
        """Check if the leave application can be cancelled"""
        if self.status != 'pending':
            return False
        
        # For regular teaching staff (not HOD)
        if self.applicant.staff_type == 'teaching' and not self.applicant.is_hod:
            return self.current_approver == 'hod'
        
        # For regular non-teaching staff (not Superintendent)
        elif self.applicant.staff_type == 'non_teaching' and not self.applicant.is_superintendent:
            return self.current_approver == 'superintendent'
        
        # For HOD (teaching staff with HOD role)
        elif self.applicant.is_hod:
            return self.current_approver == 'principal'
        
        # For Superintendent (non-teaching staff with Superintendent role)
        elif self.applicant.is_superintendent:
            return self.current_approver == 'principal'
        
        return False
    
    def get_status_display_text(self):
        """Get human-readable status text"""
        if self.status == 'pending':
            if self.current_approver == 'hod':
                return 'Pending at HOD'
            elif self.current_approver == 'superintendent':
                return 'Pending at Superintendent'
            elif self.current_approver == 'principal':
                return 'Pending at Principal'
            else:
                return 'Pending'
        elif self.status == 'approved':
            return 'Approved'
        elif self.status == 'rejected':
            return 'Rejected'
        elif self.status == 'cancelled':
            return 'Cancelled'
        return self.status
    
    class Meta:
        ordering = ['-applied_date']  # Make sure this matches your model field


    def __str__(self):
        return f"{self.applicant.name} - {self.leave_type.name}"
    
    def save(self, *args, **kwargs):
        """Calculate and store total days when saving"""
        # Calculate total days
        self.num_days = self.calculate_leave_days()
        
        # Check if this is a new record or status is changing
        is_new = self.pk is None
        
        # Save the leave application
        super().save(*args, **kwargs)
        
        # === CRITICAL: Always update user's total when leave changes ===
        if self.status == 'approved' or (not is_new and self.status != 'pending'):
            # Force user to recalculate their total
            self.applicant.get_total_days_taken()
    
    def update_user_yearly_total(self):
        """
        Update the user's yearly leave total
        """
        user = self.applicant
        current_year = date.today().year
        
        # Only update if this leave is in current year
        if self.start_date.year == current_year:
            # Get all approved leaves for this user in current year
            yearly_leaves = LeaveApplication.objects.filter(
                applicant=user,
                status='approved',
                start_date__year=current_year
            )
            
            # Calculate total days
            total_days = yearly_leaves.aggregate(
                total=models.Sum('num_days')
            )['total'] or 0.00
            
            # Update user's totals
            user.dashboard_total_days = total_days
            user.total_days_taken_current_year = total_days
            user.save(update_fields=['dashboard_total_days', 'total_days_taken_current_year'])



    # leaves/models.py - Update calculate_leave_days method
    def calculate_leave_days(self):
        """
        Calculate total leave days according to college policy:
        - Exclude Sundays
        - FN/AN sessions count as 0.5 days each
        - Full day = FN + AN = 1 day
        """
        if not self.start_date:
            return 0
        
        # Convert to date object if it's a string
        from datetime import date
        if isinstance(self.start_date, str):
            try:
                start_date = datetime.strptime(self.start_date, '%Y-%m-%d').date()
            except:
                start_date = datetime.strptime(self.start_date, '%Y-%m-%d %H:%M:%S').date()
        else:
            start_date = self.start_date
        
        # If end_date is not set, assume same as start_date
        if not self.end_date:
            end_date = start_date
        elif isinstance(self.end_date, str):
            try:
                end_date = datetime.strptime(self.end_date, '%Y-%m-%d').date()
            except:
                end_date = datetime.strptime(self.end_date, '%Y-%m-%d %H:%M:%S').date()
        else:
            end_date = self.end_date
        
        # Get start and end sessions (default to FN if not set)
        start_session = self.start_session if self.start_session else 'FN'
        end_session = self.end_session if self.end_session else 'FN'
        
        # Case 1: Same day leave
        if start_date == end_date:
            if start_session == end_session:
                return 0.5  # Half day (either FN or AN)
            else:
                return 1.0  # Full day (FN to AN)
        
        # Case 2: Multiple days leave
        from datetime import timedelta
        
        # Step 1: Count all working days between dates (excluding Sundays)
        total_working_days = 0
        current_date = start_date
        while current_date <= end_date:
            # Check if not Sunday (Sunday is 6 in Python's weekday, where Monday=0)
            if current_date.weekday() != 6:  # Not Sunday
                total_working_days += 1
            current_date += timedelta(days=1)
        
        # Step 2: Each full working day counts as 1 day
        total_days = total_working_days
        
        # Step 3: Adjust for start and end sessions
        if start_session == 'AN':
            total_days -= 0.5  # First forenoon is working
        
        if end_session == 'FN':
            total_days -= 0.5  # Last afternoon is working
        
        # Ensure minimum of 0.5 days
        return max(total_days, 0.5)    
    @property
    def total_days(self):
        """Property to access calculated leave days"""
        return self.calculate_leave_days()
    
    def save(self, *args, **kwargs):
        """Calculate and store total days when saving"""
        # Calculate total days
        self.num_days = self.calculate_leave_days()  # Store in num_days field
        
        # Call the original save method
        super().save(*args, **kwargs)

    
    def get_duration_display(self):
        """Get formatted duration string"""
        days = self.num_days
        if days == 0.5:
            return "Half day"
        elif days == 1:
            return "1 day"
        else:
            return f"{days} days"
    
    def get_session_display(self):
        """Get formatted session string"""
        if self.start_date == self.end_date or not self.end_date:
            if self.start_session == self.end_session:
                return f"{self.start_session} only"
            else:
                return f"{self.start_session} to {self.end_session}"
        else:
            sessions = []
            if self.start_session:
                sessions.append(f"Start: {self.start_session}")
            if self.end_session:
                sessions.append(f"End: {self.end_session}")
            return " | ".join(sessions)
        
    # leaves/models.py - Add these methods to LeaveApplication class

    def has_document(self):
        """Check if leave has attached document"""
        return bool(self.document)

    def get_document_url(self):
        """Get URL of the document if exists"""
        if self.document:
            return self.document.url
        return None

    def get_document_filename(self):
        """Get filename of the document"""
        if self.document:
            import os
            return os.path.basename(self.document.name)
        return None

    def get_document_type(self):
        """Get file type for display"""
        if not self.document:
            return None
        
        filename = self.document.name.lower()
        if filename.endswith('.pdf'):
            return 'pdf'
        elif filename.endswith(('.jpg', '.jpeg', '.png', '.gif', '.bmp')):
            return 'image'
        elif filename.endswith(('.doc', '.docx')):
            return 'document'
        else:
            return 'file'

    def is_image_file(self):
        """Check if document is an image"""
        return self.get_document_type() == 'image'
            
    def get_document_size(self):
        """Get human-readable file size"""
        if not self.document:
            return "N/A"
        
        try:
            size = self.document.size
            if size < 1024:
                return f"{size} B"
            elif size < 1024 * 1024:
                return f"{size/1024:.1f} KB"
            else:
                return f"{size/(1024*1024):.1f} MB"
        except:
            return "N/A"

@receiver(post_save, sender=LeaveApplication)
def update_user_totals_on_leave_change(sender, instance, created, **kwargs):
    """
    Update user's dashboard totals whenever a leave status changes
    """
    if instance.status == 'approved':
        instance.update_user_yearly_total()
    elif instance.status in ['rejected', 'cancelled']:
        # If leave is rejected or cancelled, recalculate total
        instance.update_user_yearly_total()
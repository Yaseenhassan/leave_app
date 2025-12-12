# accounts/models.py - FIXED VERSION
from django.contrib.auth.models import AbstractUser
from django.db import models
from datetime import date  # ADD THIS IMPORT

class Department(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=10, unique=True)
    
    def __str__(self):
        return f"{self.name} ({self.code})"

class User(AbstractUser):
    STAFF_TYPE_CHOICES = [
        ('teaching', 'Teaching Staff'),
        ('non_teaching', 'Non-Teaching Staff'),
    ]
    
    # Personal Information
    name = models.CharField(max_length=100)
    pen_number = models.CharField(max_length=20, unique=True, null=True, blank=True)
    designation = models.CharField(max_length=100)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)
    phone = models.CharField(max_length=15, blank=True)
    staff_type = models.CharField(max_length=20, choices=STAFF_TYPE_CHOICES, default='teaching')
    
    # Role flags
    is_hod = models.BooleanField(default=False)
    is_superintendent = models.BooleanField(default=False)
    is_principal = models.BooleanField(default=False)
    is_teaching_admin = models.BooleanField(default=False)
    is_non_teaching_admin = models.BooleanField(default=False)
    
    # Yearly Leave Tracking
    total_days_taken_current_year = models.DecimalField(
        max_digits=6, 
        decimal_places=2, 
        default=0.00,
        verbose_name="Yearly Leave Days Taken",
        help_text="Total leave days taken in current calendar year (Jan 1 - Dec 31)"
    )
    
    yearly_reset_date = models.DateField(
        null=True, 
        blank=True,
        verbose_name="Last Yearly Reset",
        help_text="Date when yearly leaves were last reset"
    )
    
    dashboard_total_days = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=0.00,
        verbose_name="Dashboard Display Total",
        help_text="Total days displayed on user dashboard"
    )

    # Timestamps
    date_joined = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.name} ({self.pen_number or 'No PEN'})"
    
    class Meta:
        ordering = ['name']
    
    # ============= FIXED METHODS =============
    
    def get_total_days_taken(self):
        """
        Get total days from STORED FIELD (not recalculating)
        Use this for dashboard display
        """
        return self.dashboard_total_days or 0.00
    
    def calculate_and_update_total(self):
        """
        Recalculate total from database and update stored fields
        Use this when leaves are approved/rejected/cancelled
        """
        from leaves.models import LeaveApplication
        
        current_year = date.today().year
        
        # Calculate actual total from database
        total_days = LeaveApplication.objects.filter(
            applicant=self,
            status='approved',
            start_date__year=current_year
        ).aggregate(
            total=models.Sum('num_days')
        )['total'] or 0.00
        
        # Update stored fields
        self.dashboard_total_days = total_days
        self.total_days_taken_current_year = total_days
        self.save(update_fields=['dashboard_total_days', 'total_days_taken_current_year'])
        
        return total_days
    
    def reset_yearly_leaves(self):
        """
        Reset ALL yearly tracking fields to zero
        """
        self.dashboard_total_days = 0.00
        self.total_days_taken_current_year = 0.00
        self.yearly_reset_date = date.today()
        self.save(update_fields=[
            'dashboard_total_days', 
            'total_days_taken_current_year',
            'yearly_reset_date'
        ])
        return True
    
    def sync_with_database(self):
        """
        Sync stored total with actual database data
        """
        return self.calculate_and_update_total()
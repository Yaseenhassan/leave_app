from django import forms
from django.core.exceptions import ValidationError
from .models import LeaveApplication, LeaveType
import datetime

class LeaveApplicationForm(forms.ModelForm):
    leave_type = forms.ModelChoiceField(
        queryset=LeaveType.objects.filter(is_active=True),
        empty_label="Select Leave Type",
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    start_date = forms.DateField(
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date',
            'min': datetime.date.today().isoformat()
        })
    )
    
    end_date = forms.DateField(
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date',
            'min': datetime.date.today().isoformat()
        })
    )
    
    start_session = forms.ChoiceField(
        choices=[('FN', 'Forenoon (FN)'), ('AN', 'Afternoon (AN)')],
        widget=forms.RadioSelect(attrs={'class': 'btn-check'}),
        initial='FN'
    )
    
    end_session = forms.ChoiceField(
        choices=[('FN', 'Forenoon (FN)'), ('AN', 'Afternoon (AN)')],
        widget=forms.RadioSelect(attrs={'class': 'btn-check'}),
        initial='FN'
    )
    
    reason = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Optional reason for leave'
        })
    )
    
    document = forms.FileField(
        required=False,
        widget=forms.FileInput(attrs={
            'class': 'form-control',
            'accept': '.pdf,.jpg,.jpeg,.png,.doc,.docx'
        })
    )
    
    class Meta:
        model = LeaveApplication
        fields = ['leave_type', 'start_date', 'start_session', 
                  'end_date', 'end_session', 'reason', 'document']
    
    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        start_session = cleaned_data.get('start_session')
        end_session = cleaned_data.get('end_session')
        
        if start_date and end_date and start_date > end_date:
            raise forms.ValidationError("End date cannot be before start date.")
        
        # Auto-calculate days
        if start_date:
            # Create a temporary instance to calculate
            temp_leave = LeaveApplication(
                start_date=start_date,
                end_date=end_date or start_date,
                start_session=start_session or 'FN',
                end_session=end_session or 'FN'
            )
            cleaned_data['num_days'] = temp_leave.calculate_leave_days()
        
        return cleaned_data
    
    def save(self, commit=True):
        # Get the model instance
        leave = super().save(commit=False)
        
        # Set the calculated days from cleaned_data
        if 'num_days' in self.cleaned_data:
            leave.num_days = self.cleaned_data['num_days']
        
        if commit:
            leave.save()
        
        return leave

class LeaveApprovalForm(forms.Form):
    action = forms.ChoiceField(
        choices=[('approve', 'Approve'), ('reject', 'Reject')],
        widget=forms.RadioSelect(attrs={'class': 'form-check-input'})
    )
    remarks = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Optional remarks'
        })
    )
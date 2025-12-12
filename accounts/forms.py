# accounts/forms.py
from django import forms
import pandas as pd
import os

class ExcelUploadForm(forms.Form):
    excel_file = forms.FileField(
        label='Upload Excel File',
        help_text='Upload Excel file (.xlsx, .xls) with user data'
    )
    
    def clean_excel_file(self):
        file = self.cleaned_data['excel_file']
        ext = os.path.splitext(file.name)[1]
        
        # Check file extension
        valid_extensions = ['.xlsx', '.xls', '.xlsm']
        if ext.lower() not in valid_extensions:
            raise forms.ValidationError('Only Excel files are allowed.')
        
        # Check file size (max 5MB)
        if file.size > 5 * 1024 * 1024:
            raise forms.ValidationError('File size should not exceed 5MB.')
        
        return file
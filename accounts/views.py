from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from leaves.models import LeaveApplication, LeaveType
from datetime import datetime
from django.contrib.auth import get_user_model
from .models import Department
from leaves.models import LeaveApplication
from datetime import date
import pandas as pd
import numpy as np
from django.db import transaction
from .forms import ExcelUploadForm
import traceback
from django.http import HttpResponse
import io

def dashboard_redirect(request):
    """Redirect users to their respective dashboards based on role"""
    if not request.user.is_authenticated:
        return redirect('login')
    if request.user.is_superuser:
        return redirect('/admin/')
    if request.user.is_hod:
        return redirect('hod_dashboard')
    elif request.user.is_superintendent:
        return redirect('superintendent_dashboard')
    elif request.user.is_principal:
        return redirect('principal_dashboard')
    elif request.user.is_teaching_admin:
        return redirect('teaching_admin_dashboard')
    elif request.user.is_non_teaching_admin:
        return redirect('non_teaching_admin_dashboard')
    elif request.user.staff_type == 'teaching':
        return redirect('teacher_dashboard')
    elif request.user.staff_type == 'non_teaching':
        return redirect('nts_dashboard')
    else:
        return redirect('/admin/')

@login_required
def teacher_dashboard(request):
    """Teacher Dashboard View"""
    if request.user.staff_type != 'teaching' or request.user.is_hod or request.user.is_principal:
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    
    leaves = LeaveApplication.objects.filter(applicant=request.user).order_by('-applied_date')
    
    # Calculate statistics
    pending_count = leaves.filter(status='pending').count()
    
    # ============= FIX THIS LINE =============
    # CHANGE FROM:
    # total_days_taken = request.user.get_total_days_taken()
    # TO:
    total_days_taken = request.user.dashboard_total_days or 0.00
    # =========================================
    
    # Get available years
    available_years = sorted(set(
        leave.applied_date.year for leave in leaves
    ), reverse=True)
    
    current_year = datetime.now().year
    if current_year not in available_years:
        available_years.append(current_year)
        available_years.sort(reverse=True)
    
    available_years = ['all'] + available_years
    
    # Get counts
    pending_count = leaves.filter(status='pending').count()
    total_leaves = leaves.filter(status='approved').count()
    leave_types = LeaveType.objects.filter(is_active=True)
    
    context = {
        'user': request.user,
        'leaves': leaves,
        'pending_count': pending_count,
        'total_leaves': total_leaves,
        'leave_types': leave_types,
        'available_years': available_years,
        'user_total_days_taken': total_days_taken,
        'current_year': date.today().year,
    }
    return render(request, 'dashboard/teacher/dashboard.html', context)

@login_required
def hod_dashboard(request):
    if not request.user.is_hod:
        messages.error(request, 'Access denied.')
        return redirect('login')
    
    # Get user's department
    department = request.user.department
    
    # Pending leaves from department teachers (for approval queue)
    pending_leaves = LeaveApplication.objects.filter(
        applicant__department=department,
        applicant__staff_type='teaching',
        applicant__is_hod=False,  # Exclude HOD themselves
        status='pending',
        current_approver='hod'
    ).order_by('-applied_date')
    
    # HOD's own leaves
    hod_leaves = LeaveApplication.objects.filter(
        applicant=request.user
    ).order_by('-applied_date')

    # Department leaves pending HOD approval (for approval queue)
    pending_count = pending_leaves.count()
    
    
    total_days_taken = request.user.dashboard_total_days or 0.00
    
    
    # Calculate statistics
    pending_hod_count = hod_leaves.filter(status='pending').count()  # HOD's OWN pending leaves
    total_leaves = hod_leaves.count()  # HOD's total leaves
    
    # Leave types for the form
    leave_types = LeaveType.objects.filter(is_active=True)
    
    context = {
        'user': request.user,
        'pending_count': pending_count,
        'pending_leaves': pending_leaves,  # Department leaves for approval queue
        'pending_hod_count': pending_hod_count,    # HOD's own pending leaves (for stats card)
        'hod_leaves': hod_leaves,
        'leave_types': leave_types,
        'department': department,
        'total_leaves': total_leaves,
        'user_total_days_taken': total_days_taken,
        'current_year': date.today().year,  
    }
    
    return render(request, 'dashboard/hod/dashboard.html', context)

@login_required
def nts_dashboard(request):
    """Non-Teaching Staff Dashboard View"""
    if request.user.staff_type != 'non_teaching' or request.user.is_superintendent or request.user.is_principal:
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    
    leaves = LeaveApplication.objects.filter(applicant=request.user).order_by('-applied_date')
    
    # Calculate statistics
    pending_count = leaves.filter(status='pending').count()
    
    # ============= FIX THIS LINE =============
    # CHANGE FROM:
    # total_days_taken = request.user.get_total_days_taken()
    # TO:
    total_days_taken = request.user.dashboard_total_days or 0.00
    # =========================================
    
    # Get available years
    available_years = sorted(set(
        leave.applied_date.year for leave in leaves
    ), reverse=True)
    
    current_year = datetime.now().year
    if current_year not in available_years:
        available_years.append(current_year)
        available_years.sort(reverse=True)
    
    available_years = ['all'] + available_years
    
    # Get counts
    pending_count = leaves.filter(status='pending').count()
    total_leaves = leaves.filter(status='approved').count()
    leave_types = LeaveType.objects.filter(is_active=True)
    
    context = {
        'user': request.user,
        'leaves': leaves,
        'pending_count': pending_count,
        'total_leaves': total_leaves,
        'leave_types': leave_types,
        'available_years': available_years,
        'user_total_days_taken': total_days_taken,
        'current_year': date.today().year,
    }
    
    return render(request, 'dashboard/nts/dashboard.html', context)

@login_required
def superintendent_dashboard(request):
    if not request.user.is_superintendent:
        messages.error(request, 'Access denied.')
        return redirect('login')
    
    # Pending leaves from non-teaching staff (excluding Superintendent themselves)
    pending_leaves = LeaveApplication.objects.filter(
        applicant__staff_type='non_teaching',
        applicant__is_superintendent=False,  # Exclude Superintendent themselves
        status='pending',
        current_approver='superintendent'
    ).order_by('-applied_date')
    
    # Superintendent's own leaves
    superintendent_leaves = LeaveApplication.objects.filter(
        applicant=request.user
    ).order_by('-applied_date')
    
    # ============= FIX THIS LINE =============
    # CHANGE FROM:
    # total_days_taken = request.user.get_total_days_taken()
    # TO:
    total_days_taken = request.user.dashboard_total_days or 0.00
    # =========================================
    
    # Calculate statistics
    pending_count = pending_leaves.count()  # NTS leaves needing approval
    pending_superintendent_leaves = superintendent_leaves.filter(status='pending').count()  # Superintendent's own pending leaves
    total_leaves = superintendent_leaves.count()  # Superintendent's total leaves
    
    # Leave types for the form
    leave_types = LeaveType.objects.filter(is_active=True)
    
    context = {
        'user': request.user,
        'pending_leaves': pending_leaves,
        'pending_count': pending_count,
        'superintendent_leaves': superintendent_leaves,
        'leave_types': leave_types,
        'pending_superintendent_leaves': pending_superintendent_leaves,  
        'user_total_days_taken': total_days_taken,
        'current_year': date.today().year,  
    }
    
    return render(request, 'dashboard/superintendent/dashboard.html', context)

@login_required
def principal_dashboard(request):
    if not request.user.is_principal:
        messages.error(request, 'Access denied.')
        return redirect('login')
    
    # Get all pending leaves (where current_approver is 'principal')
    pending_leaves = LeaveApplication.objects.filter(
        status='pending',
        current_approver='principal'
    ).order_by('-applied_date')
    
    # Calculate detailed statistics
    teaching_count = pending_leaves.filter(
        applicant__staff_type='teaching',
        applicant__is_hod=False
    ).count()
    
    non_teaching_count = pending_leaves.filter(
        applicant__staff_type='non_teaching',
        applicant__is_superintendent=False
    ).count()
    
    hod_count = pending_leaves.filter(
        applicant__is_hod=True
    ).count()
    
    superintendent_count = pending_leaves.filter(
        applicant__is_superintendent=True
    ).count()
    
    # Principal's own leaves (if any)
    principal_leaves = LeaveApplication.objects.filter(
        applicant=request.user
    ).order_by('-applied_date')
    
    context = {
        'user': request.user,
        'pending_leaves': pending_leaves,
        'pending_count': pending_leaves.count(),
        'teaching_count': teaching_count,
        'non_teaching_count': non_teaching_count,
        'hod_count': hod_count,
        'superintendent_count': superintendent_count,
        'principal_leaves': principal_leaves,
    }
    
    return render(request, 'dashboard/principal/dashboard.html', context)
    
# Get the custom User model
User = get_user_model()

# accounts/views.py - Update teaching_admin_dashboard function
# accounts/views.py - UPDATED teaching_admin_dashboard function
@login_required
def teaching_admin_dashboard(request):
    """Teaching Admin Dashboard"""
    if not request.user.is_teaching_admin:
        messages.error(request, "Access denied. Teaching admin privileges required.")
        return redirect('login')
    
    # Get all teaching leaves except cancelled and rejected
    leaves = LeaveApplication.objects.filter(
        applicant__staff_type='teaching'
    ).exclude(status__in=['cancelled', 'rejected']).select_related(
        'applicant', 'leave_type', 'applicant__department'
    ).order_by('-applied_date')
    
    # Apply filters from GET parameters
    status_filter = request.GET.get('status')
    registered_filter = request.GET.get('registered')
    department_filter = request.GET.get('department')
    designation_filter = request.GET.get('designation')
    name_search = request.GET.get('name')
    
    if status_filter:
        if status_filter == 'pending':
            leaves = leaves.filter(status='pending')
        elif status_filter == 'approved':
            leaves = leaves.filter(status='approved')
    
    if registered_filter:
        if registered_filter == 'not_registered':
            leaves = leaves.filter(status='approved', added_to_register=False)
        elif registered_filter == 'registered':
            leaves = leaves.filter(added_to_register=True)
    
    if department_filter:
        leaves = leaves.filter(applicant__department_id=department_filter)
    
    if designation_filter:
        leaves = leaves.filter(applicant__designation=designation_filter)
    
    if name_search:
        leaves = leaves.filter(
            Q(applicant__name__icontains=name_search) |
            Q(applicant__pen_number__icontains=name_search)
        )
    
    # ============= CALCULATE ONLY 2 STATISTICS =============
    # 1. Pending Approvals
    total_pending = leaves.filter(status='pending').count()
    
    # 2. To Be Registered (Approved but not added to register)
    to_be_registered_count = leaves.filter(
        status='approved', 
        added_to_register=False
    ).count()
    
    # ============= REMOVE THESE LINES =============
    # registered_count = leaves.filter(added_to_register=True).count()
    # DON'T calculate registered_count
    
    # Handle POST request for marking as registered
    if request.method == 'POST' and 'mark_registered' in request.POST:
        leave_id = request.POST.get('leave_id')
        try:
            leave = LeaveApplication.objects.get(id=leave_id)
            leave.added_to_register = True
            leave.save()
            messages.success(request, "Leave marked as added to register.")
        except:
            messages.error(request, "Error updating leave.")
        return redirect('teaching_admin_dashboard')
    
    # Get unique designations for filter dropdown
    User = get_user_model()
    designations = User.objects.filter(
        staff_type='teaching'
    ).exclude(designation__isnull=True).exclude(designation__exact='').values_list(
        'designation', flat=True
    ).distinct().order_by('designation')
    
    departments = Department.objects.all()
    
    context = {
        'leaves': leaves,
        'total_pending': total_pending,
        'to_be_registered_count': to_be_registered_count,
        # ============= REMOVE THIS LINE =============
        # 'registered_count': registered_count,  # REMOVE THIS
        'departments': departments,
        'designations': designations,
        'filters': {
            'status': status_filter,
            'registered': registered_filter,
            'department': department_filter,
            'designation': designation_filter,
            'name': name_search,
        }
    }
    
    return render(request, 'dashboard/teaching_admin/dashboard.html', context)
@login_required
def non_teaching_admin_dashboard(request):
    """Non-Teaching Admin Dashboard"""
    if not request.user.is_non_teaching_admin:
        messages.error(request, "Access denied. Non-teaching admin privileges required.")
        return redirect('login')
    
    # Get all non-teaching leaves except cancelled and rejected
    leaves = LeaveApplication.objects.filter(
        applicant__staff_type='non_teaching'
    ).exclude(status__in=['cancelled', 'rejected']).select_related(
        'applicant', 'leave_type'
    ).order_by('-applied_date')
    
    # Apply filters from GET parameters
    status_filter = request.GET.get('status')
    registered_filter = request.GET.get('registered')
    designation_filter = request.GET.get('designation')
    name_search = request.GET.get('name')
    
    if status_filter:
        if status_filter == 'pending':
            leaves = leaves.filter(status='pending')
        elif status_filter == 'approved':
            leaves = leaves.filter(status='approved')
    
    if registered_filter:
        if registered_filter == 'not_registered':
            leaves = leaves.filter(status='approved', added_to_register=False)
        elif registered_filter == 'registered':
            leaves = leaves.filter(added_to_register=True)
    
    if designation_filter:
        leaves = leaves.filter(applicant__designation=designation_filter)
    
    if name_search:
        leaves = leaves.filter(
            Q(applicant__name__icontains=name_search) |
            Q(applicant__pen_number__icontains=name_search)
        )
    
    # Calculate statistics
    total_pending = leaves.filter(status='pending').count()
    
    # Count approved leaves NOT added to register (To Be Registered)
    to_be_registered_count = leaves.filter(
        status='approved', 
        added_to_register=False
    ).count()
    
    
    
    # Handle POST request for marking as registered
    if request.method == 'POST' and 'mark_registered' in request.POST:
        leave_id = request.POST.get('leave_id')
        try:
            leave = LeaveApplication.objects.get(id=leave_id)
            leave.added_to_register = True
            leave.save()
            messages.success(request, "Leave marked as added to register.")
        except:
            messages.error(request, "Error updating leave.")
        return redirect('non_teaching_admin_dashboard')
    
    # Get unique designations for filter dropdown
    User = get_user_model()
    designations = User.objects.filter(
        staff_type='non_teaching'
    ).exclude(designation__isnull=True).exclude(designation__exact='').values_list(
        'designation', flat=True
    ).distinct().order_by('designation')
    
    context = {
        'leaves': leaves,
        'total_pending': total_pending,
        'to_be_registered_count': to_be_registered_count,
        
        'designations': designations,
        'filters': {
            'status': status_filter,
            'registered': registered_filter,
            'designation': designation_filter,
            'name': name_search,
        }
    }
    
    return render(request, 'dashboard/non_teaching_admin/dashboard.html', context)
@login_required
def profile_view(request):
    """User profile view"""
    return render(request, 'accounts/profile.html', {'user': request.user})

def upload_users(request):
    """Excel upload for users"""
    if not request.user.is_superuser:
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    
    return render(request, 'accounts/upload_users.html')


@login_required
def upload_users(request):
    """Excel upload for mass user creation"""
    if not request.user.is_superuser and not request.user.is_teaching_admin:
        messages.error(request, "Access denied. Admin privileges required.")
        return redirect('login')
    
    if request.method == 'POST':
        form = ExcelUploadForm(request.POST, request.FILES)
        
        if form.is_valid():
            excel_file = request.FILES['excel_file']
            
            try:
                # Read Excel file
                df = pd.read_excel(excel_file)
                
                # Validate required columns
                required_columns = ['name', 'username', 'email', 'designation', 'staff_type']
                missing_columns = [col for col in required_columns if col not in df.columns]
                
                if missing_columns:
                    messages.error(request, f"Missing columns: {', '.join(missing_columns)}")
                    return render(request, 'accounts/upload_users.html', {'form': form})
                
                results = {
                    'success': 0,
                    'failed': 0,
                    'skipped': 0,
                    'details': []
                }
                
                # Process each row
                with transaction.atomic():
                    for index, row in df.iterrows():
                        try:
                            # Skip if username already exists
                            if User.objects.filter(username=row['username']).exists():
                                results['skipped'] += 1
                                results['details'].append({
                                    'row': index + 2,  # +2 because Excel rows start at 1 + header
                                    'username': row['username'],
                                    'status': 'Skipped',
                                    'message': 'Username already exists'
                                })
                                continue
                            
                            # Create user
                            user = User(
                                name=row['name'],
                                username=row['username'],
                                email=row.get('email', f"{row['username']}@macollege.edu"),
                                pen_number=row.get('pen_number', ''),
                                designation=row['designation'],
                                phone=row.get('phone', ''),
                                staff_type=row['staff_type'],
                                is_active=row.get('is_active', True),
                            )
                            
                            # Set default password (username + "123" or custom)
                            default_password = row.get('password', f"{row['username']}@123")
                            user.set_password(default_password)
                            
                            # Handle department (by code or name)
                            if 'department_code' in df.columns:
                                try:
                                    dept = Department.objects.get(code=row['department_code'])
                                    user.department = dept
                                except Department.DoesNotExist:
                                    pass
                            elif 'department' in df.columns:
                                try:
                                    dept = Department.objects.get(name=row['department'])
                                    user.department = dept
                                except Department.DoesNotExist:
                                    pass
                            
                            # Set role flags
                            if 'is_hod' in df.columns:
                                user.is_hod = bool(row['is_hod'])
                            if 'is_superintendent' in df.columns:
                                user.is_superintendent = bool(row['is_superintendent'])
                            if 'is_principal' in df.columns:
                                user.is_principal = bool(row['is_principal'])
                            if 'is_teaching_admin' in df.columns:
                                user.is_teaching_admin = bool(row['is_teaching_admin'])
                            if 'is_non_teaching_admin' in df.columns:
                                user.is_non_teaching_admin = bool(row['is_non_teaching_admin'])
                            
                            user.save()
                            results['success'] += 1
                            results['details'].append({
                                'row': index + 2,
                                'username': row['username'],
                                'status': 'Success',
                                'message': 'User created successfully'
                            })
                            
                        except Exception as e:
                            results['failed'] += 1
                            results['details'].append({
                                'row': index + 2,
                                'username': row.get('username', 'N/A'),
                                'status': 'Failed',
                                'message': str(e)
                            })
                
                # Success message
                messages.success(request, 
                    f"✅ Upload completed! "
                    f"Success: {results['success']}, "
                    f"Failed: {results['failed']}, "
                    f"Skipped: {results['skipped']}"
                )
                
                # Store results in session for display
                request.session['upload_results'] = results
                
                return redirect('upload_users')
                
            except Exception as e:
                messages.error(request, f"Error processing file: {str(e)}")
                print(traceback.format_exc())
    
    else:
        form = ExcelUploadForm()
    
    # Get previous results from session
    results = request.session.get('upload_results', None)
    if results and 'details' in results:
        # Limit details for display
        results['details'] = results['details'][:50]  # Show first 50
    
    return render(request, 'accounts/upload_users.html', {
        'form': form,
        'results': results
    })

@login_required
def download_template(request):
    """Download Excel template"""
    if not request.user.is_superuser and not request.user.is_teaching_admin:
        messages.error(request, "Access denied.")
        return redirect('login')
    
    # Create sample data
    data = {
        'name': ['John Doe', 'Jane Smith', 'Robert Johnson'],
        'username': ['johndoe', 'janesmith', 'robertj'],
        'email': ['john@macollege.edu', 'jane@macollege.edu', 'robert@macollege.edu'],
        'designation': ['Assistant Professor', 'Lab Assistant', 'Clerk'],
        'staff_type': ['teaching', 'non_teaching', 'non_teaching'],
        'pen_number': ['MAC00123', 'MAC00456', 'MAC00789'],
        'phone': ['9876543210', '9876543211', '9876543212'],
        'department_code': ['MAT', 'PHY', 'ADMIN'],
        'password': ['johndoe@123', 'janesmith@123', 'robertj@123'],
        'is_hod': [False, False, False],
        'is_teaching_admin': [False, False, False],
        'is_non_teaching_admin': [False, False, False],
        'is_active': [True, True, True],
    }
    
    df = pd.DataFrame(data)
    
    # Create Excel file in memory
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Users', index=False)
        
        # Add instructions sheet
        instructions = {
            'Column': ['name', 'username', 'email', 'designation', 'staff_type', 
                      'pen_number', 'phone', 'department_code', 'password',
                      'is_hod', 'is_teaching_admin', 'is_non_teaching_admin', 'is_active'],
            'Required': ['Yes', 'Yes', 'Yes', 'Yes', 'Yes',
                        'No', 'No', 'No', 'No',
                        'No', 'No', 'No', 'No'],
            'Description': [
                'Full name of staff member',
                'Unique username for login',
                'Email address',
                'Designation/Position',
                '"teaching" or "non_teaching"',
                'PEN Number if available',
                'Phone number',
                'Department code (check from system)',
                'Password (default: username@123)',
                'TRUE for HOD, FALSE otherwise',
                'TRUE for Teaching Admin (only one!)',
                'TRUE for Non-Teaching Admin (only one!)',
                'TRUE for active, FALSE for inactive'
            ],
            'Example': [
                'John Doe',
                'johndoe',
                'john@macollege.edu',
                'Assistant Professor',
                'teaching',
                'MAC00123',
                '9876543210',
                'MAT',
                'johndoe@123',
                'FALSE',
                'FALSE',
                'FALSE',
                'TRUE'
            ]
        }
        
        df_instructions = pd.DataFrame(instructions)
        df_instructions.to_excel(writer, sheet_name='Instructions', index=False)
    
    output.seek(0)
    
    # Create response
    response = HttpResponse(
        output,
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="user_upload_template.xlsx"'
    
    return response

@login_required
def download_upload_report(request):
    """Download upload results as Excel"""
    if not request.user.is_superuser and not request.user.is_teaching_admin:
        messages.error(request, "Access denied.")
        return redirect('login')
    
    results = request.session.get('upload_results', None)
    if not results or 'details' not in results:
        messages.error(request, "No upload results found.")
        return redirect('upload_users')
    
    # Convert results to DataFrame
    df = pd.DataFrame(results['details'])
    
    # Create Excel file
    output = io.BytesIO()
    df.to_excel(output, index=False, sheet_name='Upload Results')
    output.seek(0)
    
    response = HttpResponse(
        output,
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="upload_report.xlsx"'
    
    return response
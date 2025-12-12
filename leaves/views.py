from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_POST
from django.utils import timezone
from datetime import datetime, timedelta
import json
from .models import LeaveApplication, LeaveType
from accounts.models import User
from leaves.forms import LeaveApplicationForm
from django.http import JsonResponse
import os
from django.views.decorators.http import require_GET, require_POST  
# ==================== LEAVE APPLICATION ====================

@login_required
def apply_leave(request):
    """Apply for leave (for teachers and non-teaching staff)"""
    if request.method == 'POST':
        try:
            leave_type_id = request.POST.get('leave_type')
            start_date_str = request.POST.get('start_date')  # Rename to _str
            end_date_str = request.POST.get('end_date')      # Rename to _str
            start_session = request.POST.get('start_session', 'FN')
            end_session = request.POST.get('end_session', 'FN')
            reason = request.POST.get('reason', '')
            
            # Validate required fields
            if not all([leave_type_id, start_date_str, end_date_str]):
                messages.error(request, 'Please fill all required fields.')
                return redirect('teacher_dashboard')  # Redirect back
            
            # Parse dates to DATE OBJECTS
            from datetime import datetime
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()  # Date object
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()      # Date object
            
            # Validate dates
            if start_date > end_date:
                messages.error(request, 'End date cannot be before start date.')
                return redirect('teacher_dashboard')
            
            if start_date < timezone.now().date():
                messages.error(request, 'Cannot apply for leave in the past.')
                return redirect('teacher_dashboard')
            
            # Determine current approver based on staff type
            if request.user.staff_type == 'teaching':
                current_approver = 'hod'
                redirect_url = 'teacher_dashboard'
            else:
                current_approver = 'superintendent'
                redirect_url = 'nts_dashboard'
            
            # FIXED: Create leave application with DATE OBJECTS, not strings
            leave = LeaveApplication.objects.create(
                applicant=request.user,
                leave_type_id=leave_type_id,
                start_date=start_date,  # DATE OBJECT (not start_date_str)
                end_date=end_date,      # DATE OBJECT (not end_date_str)
                start_session=start_session,
                end_session=end_session,
                reason=reason,
                status='pending',
                current_approver=current_approver,
                applied_date=timezone.now()
            )
            
            # Calculate total days - this should work now with date objects
            leave.num_days = leave.calculate_leave_days()
            leave.save()
            
            # Handle document upload
            if 'document' in request.FILES:
                leave.document = request.FILES['document']
                leave.save()
            
            messages.success(request, 'Leave application submitted successfully!')
            return redirect(redirect_url)
            
        except Exception as e:
            messages.error(request, f'Error submitting leave: {str(e)}')
            # Redirect back to appropriate dashboard
            if request.user.staff_type == 'teaching':
                return redirect('teacher_dashboard')
            else:
                return redirect('nts_dashboard')
    
    # GET request - Redirect to dashboard
    if request.user.staff_type == 'teaching':
        return redirect('teacher_dashboard')
    else:
        return redirect('nts_dashboard')
# leaves/views.py - Update hod_apply_leave function
# leaves/views.py - Update hod_apply_leave function
@login_required
def hod_apply_leave(request):
    """HOD applies for leave (goes directly to principal)"""
    if not request.user.is_hod:
        messages.error(request, 'Access denied.')
        return redirect('hod_dashboard')
    
    if request.method == 'POST':
        # Use the form with request.FILES for document upload
        form = LeaveApplicationForm(request.POST, request.FILES)
        
        if form.is_valid():
            try:
                # Save form without committing
                leave = form.save(commit=False)
                
                # Set HOD-specific fields
                leave.applicant = request.user
                leave.current_approver = 'principal'  # HOD goes directly to principal
                leave.applied_date = timezone.now()
                leave.status = 'pending'
                
                # Save the leave application
                leave.save()
                
                # The form's clean() method already calculated num_days
                # But let's ensure it's saved by calling save() again
                leave.save()
                
                messages.success(request, 'Leave application submitted successfully! Sent directly to Principal.')
                return redirect('hod_dashboard')
                
            except Exception as e:
                messages.error(request, f'Error submitting leave: {str(e)}')
                return redirect('hod_dashboard')
        else:
            # Display form errors
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{field}: {error}")
            return redirect('hod_dashboard')
    
    # GET request - Redirect to HOD dashboard
    return redirect('hod_dashboard')
# ==================== LEAVE MANAGEMENT ====================

@login_required
def my_leaves(request):
    """View user's own leave applications"""
    leaves = LeaveApplication.objects.filter(applicant=request.user).order_by('-applied_date')
    
    # Filter by year if provided
    year_filter = request.GET.get('year', 'all')
    if year_filter != 'all':
        try:
            year = int(year_filter)
            leaves = leaves.filter(applied_date__year=year)
        except ValueError:
            pass
    
    # Filter by status if provided
    status_filter = request.GET.get('status', '')
    if status_filter:
        leaves = leaves.filter(status=status_filter)
    
    # Get available years
    available_years = sorted(set(
        leave.applied_date.year for leave in LeaveApplication.objects.filter(applicant=request.user)
    ), reverse=True)
    
    current_year = datetime.now().year
    if current_year not in available_years:
        available_years.append(current_year)
        available_years.sort(reverse=True)
    
    available_years = ['all'] + available_years
    
    context = {
        'leaves': leaves,
        'available_years': available_years,
        'status_filter': status_filter,
        'year_filter': year_filter,
        'user': request.user,
    }
    return render(request, 'leaves/my_leaves.html', context)

@login_required
def view_leave(request, pk):
    """View detailed leave application"""
    leave = get_object_or_404(LeaveApplication, pk=pk)
    
    # Check permission
    if leave.applicant != request.user and not request.user.is_staff:
        messages.error(request, 'You are not authorized to view this leave application.')
        return redirect('dashboard')
    
    context = {
        'leave': leave,
        'user': request.user,
    }
    return render(request, 'leaves/view_leave.html', context)

@login_required
@require_POST
def cancel_leave(request, pk):
    """Cancel a pending leave application"""
    try:
        leave = get_object_or_404(LeaveApplication, pk=pk)
        
        print(f"=== CANCEL DEBUG ===")
        print(f"Leave ID: {leave.id}")
        print(f"Applicant: {leave.applicant.name}")
        print(f"User: {request.user.name}")
        print(f"Status: {leave.status}")
        print(f"Current Approver: {leave.current_approver}")
        
        # Check if user is authorized
        if leave.applicant != request.user:
            print("ERROR: User not the applicant")
            return JsonResponse({
                'success': False,
                'error': 'You can only cancel your own leave applications.'
            }, status=403)
        
        # Check if leave can be cancelled
        if not leave.can_cancel():
            print("ERROR: Cannot cancel - conditions not met")
            return JsonResponse({
                'success': False,
                'error': 'This leave cannot be cancelled. It may have already been approved or is not in a cancellable state.'
            }, status=400)
        
        # Cancel the leave
        leave.status = 'cancelled'
        leave.current_approver = None
        leave.save()
        
        print("SUCCESS: Leave cancelled")
        return JsonResponse({
            'success': True,
            'message': 'Leave application cancelled successfully.'
        })
        
    except Exception as e:
        print(f"EXCEPTION: {str(e)}")
        import traceback
        traceback.print_exc()
        
        return JsonResponse({
            'success': False,
            'error': f'Error cancelling leave: {str(e)}'
        }, status=500)

# ==================== APPROVAL PROCESS ====================

@login_required
def pending_approvals(request):
    """View pending approvals for HOD"""
    if not request.user.is_hod:
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    
    pending_leaves = LeaveApplication.objects.filter(
        applicant__department=request.user.department,
        status='pending',
        current_approver='hod'
    ).order_by('applied_date')
    
    context = {
        'pending_leaves': pending_leaves,
        'user': request.user,
    }
    return render(request, 'leaves/pending_approvals.html', context)

@login_required
@require_POST
def process_approval(request, pk):
    """HOD processes approval for teaching staff leaves"""
    if not request.user.is_hod:
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    leave = get_object_or_404(LeaveApplication, pk=pk)
    
    if leave.current_approver != 'hod':
        return JsonResponse({'error': 'This leave is not pending at HOD level'}, status=400)
    
    action = request.POST.get('action')
    rejection_reason = request.POST.get('rejection_reason', '')
    
    if action == 'approve':
        leave.current_approver = 'principal'
        leave.approved_by_hod = request.user
        leave.approval_date_hod = timezone.now()
        leave.save()
        
        messages.success(request, 'Leave application approved and forwarded to Principal')
        
    elif action == 'reject':
        leave.status = 'rejected'
        leave.current_approver = None
        leave.rejection_reason = rejection_reason
        leave.approved_by_hod = request.user
        leave.approval_date_hod = timezone.now()  
        leave.save()
        
        messages.success(request, 'Leave application rejected')
    
    return redirect('hod_dashboard')

@login_required
@require_POST
def superintendent_process_approval(request, pk):
    """Superintendent processes approval for non-teaching staff leaves"""
    if not request.user.is_superintendent:
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    leave = get_object_or_404(LeaveApplication, pk=pk)
    
    if leave.current_approver != 'superintendent':
        return JsonResponse({'error': 'This leave is not pending at superintendent level'}, status=400)
    
    action = request.POST.get('action')
    rejection_reason = request.POST.get('rejection_reason', '')
    
    if action == 'approve':
        leave.current_approver = 'principal'
        leave.approved_by_superintendent = request.user
        leave.approval_date_superintendent = timezone.now()
        leave.save()
        
        messages.success(request, 'Leave application approved and forwarded to Principal')
        
    elif action == 'reject':
        leave.status = 'rejected'
        leave.current_approver = None
        leave.rejection_reason = rejection_reason
        leave.approved_by_superintendent = request.user
        leave.approval_date_superintendent = timezone.now()
        leave.save()
        
        messages.success(request, 'Leave application rejected')
    
    return redirect('superintendent_dashboard')

@login_required
@require_POST
def principal_process_approval(request, pk):
    """Principal processes final approval for all leaves - returns JSON"""
    if not request.user.is_principal:
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    try:
        leave = get_object_or_404(LeaveApplication, pk=pk)
        
        if leave.current_approver != 'principal':
            return JsonResponse({'error': 'This leave is not pending at principal level'}, status=400)
        
        action = request.POST.get('action')
        rejection_reason = request.POST.get('rejection_reason', '')
        
        if action == 'approve':
            leave.status = 'approved'
            leave.current_approver = None
            leave.approved_by_principal = request.user
            leave.approval_date_principal = timezone.now()
            leave.save()
            
            return JsonResponse({'success': True, 'message': 'Leave approved successfully'})
            
        elif action == 'reject':
            leave.status = 'rejected'
            leave.current_approver = None
            leave.rejection_reason = rejection_reason
            leave.approved_by_principal = request.user
            leave.approval_date_principal = timezone.now()
            leave.save()
            
            return JsonResponse({'success': True, 'message': 'Leave rejected successfully'})
        else:
            return JsonResponse({'error': 'Invalid action'}, status=400)
            
    except Exception as e:
        return JsonResponse({'error': f'Error: {str(e)}'}, status=500)
    
# ==================== ADMIN VIEWS ====================

@login_required
def all_leaves(request):
    """View all leaves (for admin)"""
    if not request.user.is_superuser:
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    
    leaves = LeaveApplication.objects.all().order_by('-applied_date')
    
    # Apply filters
    staff_type = request.GET.get('staff_type', '')
    status = request.GET.get('status', '')
    
    if staff_type:
        leaves = leaves.filter(applicant__staff_type=staff_type)
    
    if status:
        leaves = leaves.filter(status=status)
    
    context = {
        'leaves': leaves,
        'staff_type': staff_type,
        'status': status,
        'user': request.user,
    }
    return render(request, 'leaves/all_leaves.html', context)

@login_required
def department_leaves(request):
    """View department leaves (for HOD)"""
    if not request.user.is_hod:
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    
    leaves = LeaveApplication.objects.filter(
        applicant__department=request.user.department
    ).order_by('-applied_date')
    
    context = {
        'leaves': leaves,
        'user': request.user,
    }
    return render(request, 'leaves/department_leaves.html', context)

# ==================== REPORTS ====================

@login_required
def leave_report(request):
    """Generate leave reports"""
    if not (request.user.is_hod or request.user.is_principal or 
            request.user.is_teaching_admin or request.user.is_non_teaching_admin):
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    
    # Default to current month
    today = datetime.now()
    start_date = request.GET.get('start_date', today.replace(day=1).strftime('%Y-%m-%d'))
    end_date = request.GET.get('end_date', today.strftime('%Y-%m-%d'))
    
    try:
        start = datetime.strptime(start_date, '%Y-%m-%d').date()
        end = datetime.strptime(end_date, '%Y-%m-%d').date()
    except ValueError:
        start = today.replace(day=1).date()
        end = today.date()
    
    # Base queryset
    leaves = LeaveApplication.objects.filter(
        applied_date__date__range=[start, end]
    )
    
    # Filter by department if HOD
    if request.user.is_hod:
        leaves = leaves.filter(applicant__department=request.user.department)
    
    # Filter by staff type
    staff_type = request.GET.get('staff_type', '')
    if staff_type:
        leaves = leaves.filter(applicant__staff_type=staff_type)
    
    # Filter by status
    status = request.GET.get('status', '')
    if status:
        leaves = leaves.filter(status=status)
    
    # Calculate statistics
    total_leaves = leaves.count()
    approved_leaves = leaves.filter(status='approved').count()
    pending_leaves = leaves.filter(status='pending').count()
    rejected_leaves = leaves.filter(status='rejected').count()
    
    context = {
        'leaves': leaves,
        'start_date': start,
        'end_date': end,
        'staff_type': staff_type,
        'status': status,
        'total_leaves': total_leaves,
        'approved_leaves': approved_leaves,
        'pending_leaves': pending_leaves,
        'rejected_leaves': rejected_leaves,
        'user': request.user,
    }
    return render(request, 'leaves/report.html', context)

@login_required
def superintendent_apply_leave(request):
    """Handle superintendent's own leave application (goes directly to Principal)"""
    if not request.user.is_superintendent:
        return redirect('login')
    
    if request.method == 'POST':
        try:
            # Get form data
            leave_type_id = request.POST.get('leave_type')
            start_date_str = request.POST.get('start_date')
            end_date_str = request.POST.get('end_date')
            start_session = request.POST.get('start_session', 'FN')
            end_session = request.POST.get('end_session', 'FN')
            reason = request.POST.get('reason', '')
            
            # Validate required fields
            if not all([leave_type_id, start_date_str, end_date_str]):
                messages.error(request, 'Please fill all required fields.')
                return redirect('superintendent_dashboard')
            
            # Convert string dates to date objects
            from datetime import datetime
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
            
            # Validate dates
            if start_date > end_date:
                messages.error(request, 'End date cannot be before start date.')
                return redirect('superintendent_dashboard')
            
            if start_date < timezone.now().date():
                messages.error(request, 'Cannot apply for leave in the past.')
                return redirect('superintendent_dashboard')
            
            # Create leave application with date OBJECTS, not strings
            leave = LeaveApplication.objects.create(
                applicant=request.user,
                leave_type_id=leave_type_id,
                start_date=start_date,  # DATE OBJECT, not string
                end_date=end_date,      # DATE OBJECT, not string
                start_session=start_session,
                end_session=end_session,
                reason=reason,
                status='pending',
                current_approver='principal',  # Direct to principal
                applied_date=timezone.now()
            )
            
            # Calculate days using college policy method
            leave.num_days = leave.calculate_leave_days()
            leave.save()  # Save with calculated days
            
            # Handle document upload
            if 'document' in request.FILES:
                leave.document = request.FILES['document']
                leave.save()
            
            messages.success(request, 'Leave application submitted successfully! Sent to Principal.')
            
        except ValueError as e:
            messages.error(request, f'Invalid date format: {str(e)}')
        except Exception as e:
            messages.error(request, f'Error submitting leave: {str(e)}')
    
    return redirect('superintendent_dashboard')


# ==================== UTILITY FUNCTIONS ====================

@login_required
def test_cancel_rules(request):
    """Debug view to test cancellation rules"""
    user = request.user
    
    # Get user's leaves
    leaves = LeaveApplication.objects.filter(applicant=user).order_by('-applied_date')
    
    test_results = []
    for leave in leaves:
        test_results.append({
            'id': leave.id,
            'leave_type': leave.leave_type.name,
            'status': leave.status,
            'current_approver': leave.current_approver,
            'can_cancel': leave.can_cancel(),
            'reason': '',
        })
        
        if leave.status != 'pending':
            test_results[-1]['reason'] = f'Status is {leave.status}, not pending'
        elif user.staff_type == 'teaching' and not user.is_hod:
            test_results[-1]['reason'] = f'Teaching staff needs current_approver=hod (currently: {leave.current_approver})'
        elif user.staff_type == 'non_teaching' and not user.is_superintendent:
            test_results[-1]['reason'] = f'NTS needs current_approver=superintendent (currently: {leave.current_approver})'
        elif user.is_hod or user.is_superintendent:
            test_results[-1]['reason'] = f'HOD/Superintendent needs current_approver=principal (currently: {leave.current_approver})'
    
    context = {
        'user': user,
        'test_results': test_results,
        'user_type': f"{user.staff_type} {'(HOD)' if user.is_hod else '(Superintendent)' if user.is_superintendent else ''}",
    }
    
    return render(request, 'leaves/test_cancel.html', context)


@login_required
@require_GET
def get_leave_details_json(request, leave_id):
    """API endpoint to get leave details with document info (JSON response)"""
    try:
        # Get the leave application
        leave = LeaveApplication.objects.select_related(
            'applicant', 'leave_type', 'applicant__department'
        ).get(id=leave_id)
        
        # Check if user has permission to view this leave
        can_view = False
        user = request.user
        
        # User can view their own leaves
        if leave.applicant == user:
            can_view = True
        # HOD can view department leaves
        elif user.is_hod and hasattr(user, 'department') and leave.applicant.department == user.department:
            can_view = True
        # Superintendent can view NTS leaves
        elif user.is_superintendent and leave.applicant.staff_type == 'non_teaching':
            can_view = True
        # Principal can view all
        elif user.is_principal:
            can_view = True
        # Admin roles can view
        elif user.is_teaching_admin and leave.applicant.staff_type == 'teaching':
            can_view = True
        elif user.is_non_teaching_admin and leave.applicant.staff_type == 'non_teaching':
            can_view = True
        
        if not can_view:
            return JsonResponse({
                'success': False, 
                'error': 'You do not have permission to view this leave application.'
            }, status=403)
        
        # Format dates
        def format_date(date_obj):
            if isinstance(date_obj, str):
                try:
                    date_obj = datetime.strptime(date_obj, '%Y-%m-%d').date()
                except:
                    pass
            if hasattr(date_obj, 'strftime'):
                return date_obj.strftime('%d-%m-%Y')
            return str(date_obj)
        
        # Prepare response data
        data = {
            'success': True,
            'leave': {
                'id': leave.id,
                'applicant_name': leave.applicant.get_full_name() or leave.applicant.username,
                'department': leave.applicant.department.name if hasattr(leave.applicant, 'department') and leave.applicant.department else 'Not specified',
                'pen_number': leave.applicant.pen_number or 'N/A',
                'designation': leave.applicant.designation or 'Not specified',
                'leave_type': leave.leave_type.name,
                'start_date': format_date(leave.start_date),
                'end_date': format_date(leave.end_date),
                'start_session': leave.get_start_session_display(),
                'end_session': leave.get_end_session_display(),
                'number_of_days': str(leave.num_days) if hasattr(leave, 'num_days') else str(leave.total_days),
                'reason': leave.reason or 'No reason provided',
                'status': leave.get_status_display(),
                'status_color': get_status_color(leave.status),
                'current_approver': leave.current_approver or 'N/A',
                'applied_date': leave.applied_date.strftime('%d-%m-%Y %H:%M') if leave.applied_date else 'N/A',
                'can_cancel': leave.can_cancel(),
                'has_document': leave.has_document(),
            }
        }
        
        # Add document info if exists
        # Add document info if exists
        if leave.has_document():
            uploaded_at = leave.applied_date.strftime('%d-%m-%Y %H:%M') if leave.applied_date else 'N/A'
            
            # Get file size safely
            file_size = 'N/A'
            if hasattr(leave, 'get_document_size'):
                try:
                    file_size = leave.get_document_size()  # ✅ FIXED: Use leave, not self
                except:
                    file_size = 'N/A'
            
            data['leave'].update({
                'document_url': leave.get_document_url(),
                'document_name': leave.get_document_filename(),
                'document_type': leave.get_document_type(),
                'is_image': leave.is_image_file(),
                'uploaded_at': uploaded_at,
                'file_size': file_size  # ✅ FIXED
            })
        
       
        # ============ UPDATED TIMELINE LOGIC FOR HOD'S OWN LEAVES ============
        approval_timeline = []

        # ALWAYS show application submission
        approval_timeline.append({
            'approver': 'Application',
            'name': leave.applicant.get_full_name() or leave.applicant.username,
            'date': leave.applied_date.strftime('%d/%m/%Y %H:%M'),
            'status': 'Submitted',
            'icon': 'paper-plane',
            'color': 'info'
        })

        # ============ CHECK IF THIS IS HOD'S OWN LEAVE ============
        is_hod_own_leave = leave.applicant.is_hod
        is_superintendent_own_leave = leave.applicant.is_superintendent

        # FOR HOD'S OWN LEAVES - Skip HOD approval in timeline
        if not is_hod_own_leave:
            # Regular teaching staff - Show HOD approval/rejection
            if leave.approval_date_hod:
                hod_status = 'Approved' if leave.status != 'rejected' or leave.current_approver != 'hod' else 'Rejected'
                hod_icon = 'check-circle' if hod_status == 'Approved' else 'times-circle'
                hod_color = 'success' if hod_status == 'Approved' else 'danger'
                
                approval_timeline.append({
                    'approver': 'HOD',
                    'name': leave.approved_by_hod.get_full_name() if leave.approved_by_hod else 'Head of Department',
                    'date': leave.approval_date_hod.strftime('%d/%m/%Y %H:%M'),
                    'status': hod_status,
                    'icon': hod_icon,
                    'color': hod_color,
                    'reason': leave.rejection_reason if hod_status == 'Rejected' else None
                })

        # FOR SUPERINTENDENT'S OWN LEAVES - Skip Superintendent approval in timeline
        if not is_superintendent_own_leave and leave.applicant.staff_type == 'non_teaching':
            # Regular NTS staff - Show Superintendent approval/rejection
            if leave.approval_date_superintendent:
                sup_status = 'Approved' if leave.status != 'rejected' or leave.current_approver != 'superintendent' else 'Rejected'
                sup_icon = 'check-circle' if sup_status == 'Approved' else 'times-circle'
                sup_color = 'success' if sup_status == 'Approved' else 'danger'
                
                approval_timeline.append({
                    'approver': 'Superintendent',
                    'name': leave.approved_by_superintendent.get_full_name() if leave.approved_by_superintendent else 'Superintendent',
                    'date': leave.approval_date_superintendent.strftime('%d/%m/%Y %H:%M'),
                    'status': sup_status,
                    'icon': sup_icon,
                    'color': sup_color,
                    'reason': leave.rejection_reason if sup_status == 'Rejected' else None
                })

        # ============ PRINCIPAL ACTION - FOR ALL LEAVES ============
        if leave.approval_date_principal:
            prin_status = 'Approved' if leave.status == 'approved' else 'Rejected'
            prin_icon = 'check-circle' if prin_status == 'Approved' else 'times-circle'
            prin_color = 'success' if prin_status == 'Approved' else 'danger'
            
            # For HOD's own leaves - Special message
            approver_name = 'Principal'
            if prin_status == 'Rejected':
                if is_hod_own_leave:
                    approval_timeline.append({
                        'approver': 'Principal',
                        'name': leave.approved_by_principal.get_full_name() if leave.approved_by_principal else 'Principal',
                        'date': leave.approval_date_principal.strftime('%d/%m/%Y %H:%M'),
                        'status': 'Rejected',
                        'icon': 'times-circle',
                        'color': 'danger',
                        'reason': leave.rejection_reason or 'No reason provided',
                        'note': 'Direct application to Principal'
                    })
                elif is_superintendent_own_leave:
                    approval_timeline.append({
                        'approver': 'Principal',
                        'name': leave.approved_by_principal.get_full_name() if leave.approved_by_principal else 'Principal',
                        'date': leave.approval_date_principal.strftime('%d/%m/%Y %H:%M'),
                        'status': 'Rejected',
                        'icon': 'times-circle',
                        'color': 'danger',
                        'reason': leave.rejection_reason or 'No reason provided',
                        'note': 'Direct application to Principal'
                    })
                else:
                    approval_timeline.append({
                        'approver': 'Principal',
                        'name': leave.approved_by_principal.get_full_name() if leave.approved_by_principal else 'Principal',
                        'date': leave.approval_date_principal.strftime('%d/%m/%Y %H:%M'),
                        'status': 'Rejected',
                        'icon': 'times-circle',
                        'color': 'danger',
                        'reason': leave.rejection_reason or 'No reason provided'
                    })
            else:
                # Approved
                approval_timeline.append({
                    'approver': 'Principal',
                    'name': leave.approved_by_principal.get_full_name() if leave.approved_by_principal else 'Principal',
                    'date': leave.approval_date_principal.strftime('%d/%m/%Y %H:%M'),
                    'status': 'Approved',
                    'icon': 'check-circle',
                    'color': 'success'
                })

        # ============ FALLBACK FOR DIRECT REJECTIONS ============
        elif leave.status == 'rejected':
            # Check if this is a direct Principal rejection (no intermediate approvers)
            if is_hod_own_leave or is_superintendent_own_leave:
                # HOD/Superintendent's own leave rejected by Principal directly
                approval_timeline.append({
                    'approver': 'Principal',
                    'name': 'Principal',
                    'date': leave.updated_date.strftime('%d/%m/%Y %H:%M') if leave.updated_date else 'N/A',
                    'status': 'Rejected',
                    'icon': 'times-circle',
                    'color': 'danger',
                    'reason': leave.rejection_reason or 'No reason provided',
                    'note': 'Direct application to Principal'
                })
            else:
                # Regular rejection flow
                if leave.current_approver == 'hod' or (not leave.approval_date_principal and not leave.approval_date_superintendent):
                    approver = 'HOD'
                    date_field = leave.approval_date_hod or leave.updated_date
                elif leave.current_approver == 'superintendent':
                    approver = 'Superintendent'
                    date_field = leave.approval_date_superintendent or leave.updated_date
                elif leave.current_approver == 'principal':
                    approver = 'Principal'
                    date_field = leave.approval_date_principal or leave.updated_date
                else:
                    approver = 'System'
                    date_field = leave.updated_date
                
                approval_timeline.append({
                    'approver': approver,
                    'name': approver,
                    'date': date_field.strftime('%d/%m/%Y %H:%M') if date_field else 'N/A',
                    'status': 'Rejected',
                    'icon': 'times-circle',
                    'color': 'danger',
                    'reason': leave.rejection_reason or 'No reason provided'
                })

        data['leave']['approval_timeline'] = approval_timeline                
        return JsonResponse(data)
        
    except LeaveApplication.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Leave application not found.'}, status=404)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

def get_status_color(status):
    """Map status to Bootstrap color class"""
    status_colors = {
        'pending': 'warning',
        'approved': 'success',
        'rejected': 'danger',
        'cancelled': 'secondary',
    }
    return status_colors.get(status.lower(), 'secondary')
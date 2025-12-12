from django.urls import path
from . import views
from leaves.views import superintendent_apply_leave
urlpatterns = [
    # Leave Application
    path('apply/', views.apply_leave, name='apply_leave'),
    path('hod-apply/', views.hod_apply_leave, name='hod_apply_leave'),
    
    path('superintendent/apply-leave/', superintendent_apply_leave, name='superintendent_apply_leave'),
    
    # Leave Management
    path('my-leaves/', views.my_leaves, name='my_leaves'),
    path('view/<int:pk>/', views.view_leave, name='view_leave'),
    path('cancel/<int:pk>/', views.cancel_leave, name='cancel_leave'),
    
    # Approval Process
    path('pending-approvals/', views.pending_approvals, name='pending_approvals'),
    path('process-approval/<int:pk>/', views.process_approval, name='process_approval'),
    path('superintendent-process-approval/<int:pk>/', views.superintendent_process_approval, name='superintendent_process_approval'),
    path('principal-process-approval/<int:pk>/', views.principal_process_approval, name='principal_process_approval'),
    
    # Admin Views
    path('all-leaves/', views.all_leaves, name='all_leaves'),
    path('department-leaves/', views.department_leaves, name='department_leaves'),
    
    # Reports
    path('report/', views.leave_report, name='leave_report'),
    
    # Debug/Test
    path('test-cancel/', views.test_cancel_rules, name='test_cancel_rules'),

    #  for document viewing
    path('get-leave-details/<int:leave_id>/', views.get_leave_details_json, name='get_leave_details_json'),
]
# leave_system_final/context_processors.py
from datetime import date

def dashboard_totals(request):
    """Add consistent total days variable to ALL templates"""
    if request.user.is_authenticated:
        return {
            'user_total_days_taken': request.user.get_total_days_taken(),
            'current_year': date.today().year,
        }
    return {}
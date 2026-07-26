from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.db.models import Q

from .models import SystemLog, Alert
from inventory.models import Device


@login_required
def logs_list(request):
    """System logs view"""
    # Search
    search_query = request.GET.get('search', '')
    logs = SystemLog.objects.all()
    
    if search_query:
        logs = logs.filter(
            Q(user__username__icontains=search_query) |
            Q(model_name__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(action__icontains=search_query)
        )
    
    # Pagination
    page = int(request.GET.get('page', 1))
    per_page = 25
    total_items = logs.count()
    total_pages = (total_items + per_page - 1) // per_page
    
    if page < 1:
        page = 1
    if page > total_pages:
        page = total_pages
    
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    paginated_logs = list(logs.order_by('-timestamp')[start_idx:end_idx])
    
    context = {
        'logs': paginated_logs,
        'search_query': search_query,
        'page': page,
        'total_pages': total_pages,
        'active_tab': 'logs',
    }
    
    return render(request, 'logs/logs.html', context)


@login_required
def alerts_list(request):
    """Active alerts view"""
    # Get active alerts
    alerts = Alert.objects.filter(status='active').order_by('days_remaining')
    
    # Search
    search_query = request.GET.get('search', '')
    if search_query:
        alerts = alerts.filter(
            Q(device__hostname__icontains=search_query) |
            Q(message__icontains=search_query)
        )
    
    # Acknowledge alert
    if request.method == 'POST' and request.POST.get('acknowledge_id'):
        alert_id = request.POST.get('acknowledge_id')
        try:
            alert = Alert.objects.get(pk=alert_id)
            alert.status = 'acknowledged'
            alert.acknowledged_by = request.user
            from django.utils import timezone
            alert.acknowledged_at = timezone.now()
            alert.save()
            return redirect('logs:alerts_list')
        except Alert.DoesNotExist:
            pass
    
    context = {
        'alerts': alerts,
        'search_query': search_query,
        'active_tab': 'alerts',
    }
    
    return render(request, 'logs/alerts.html', context)

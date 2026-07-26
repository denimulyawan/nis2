from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from datetime import date

from inventory.models import Device


@login_required
def dashboard(request):
    """Dashboard with pie charts and expiry tables"""
    # Only non-deleted devices
    devices = Device.objects.filter(deleted_at__isnull=True)
    
    # Pie Chart 1: Distribution by Device Type
    device_type_data = devices.values('device_type').annotate(
        count=Count('id')
    ).order_by('-count')[:10]
    
    # Pie Chart 2: Distribution by Brand
    brand_data = devices.values('brand').annotate(
        count=Count('id')
    ).order_by('-count')[:10]
    
    # Top 10 License Expiry (closest first)
    today = date.today()
    license_expiry = devices.filter(license_expiry__isnull=False).exclude(
        license_expiry__lt=today
    ).extra(
        select={'days_remaining': "license_expiry - CURRENT_DATE"}
    ).order_by('license_expiry')[:10]
    
    # Add days_remaining calculation
    for device in license_expiry:
        if device.license_expiry:
            device.days_remaining = (device.license_expiry - today).days
    
    # Top 10 Contract Expiry (closest first)
    contract_expiry = devices.filter(contract_expiry__isnull=False).exclude(
        contract_expiry__lt=today
    ).extra(
        select={'days_remaining': "contract_expiry - CURRENT_DATE"}
    ).order_by('contract_expiry')[:10]
    
    for device in contract_expiry:
        if device.contract_expiry:
            device.days_remaining = (device.contract_expiry - today).days
    
    context = {
        'device_type_data': list(device_type_data),
        'brand_data': list(brand_data),
        'license_expiry': license_expiry,
        'contract_expiry': contract_expiry,
    }
    
    return render(request, 'dashboard/dashboard.html', context)

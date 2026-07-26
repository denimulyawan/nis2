from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Count
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
import json
import openpyxl
from io import BytesIO

from .models import Device, DropdownOption
from logs.models import SystemLog, Alert


@login_required
def inventory_list(request):
    """Main inventory page with filtering, search, and pagination"""
    # Get all non-deleted devices
    devices = Device.objects.filter(deleted_at__isnull=True)
    
    # Global Search
    search_query = request.GET.get('search', '')
    if search_query:
        devices = devices.filter(
            Q(hostname__icontains=search_query) |
            Q(brand__icontains=search_query) |
            Q(device_type__icontains=search_query) |
            Q(model__icontains=search_query) |
            Q(serial_number__icontains=search_query) |
            Q(ip_address__icontains=search_query) |
            Q(customer__icontains=search_query) |
            Q(location__icontains=search_query) |
            Q(notes__icontains=search_query)
        )
    
    # Advanced Filters
    brand_filter = request.GET.get('brand', '')
    if brand_filter:
        devices = devices.filter(brand=brand_filter)
    
    device_type_filter = request.GET.get('device_type', '')
    if device_type_filter:
        devices = devices.filter(device_type=device_type_filter)
    
    status_filter = request.GET.get('status', '')
    if status_filter:
        devices = devices.filter(status=status_filter)
    
    location_filter = request.GET.get('location', '')
    if location_filter:
        devices = devices.filter(location=location_filter)
    
    owner_filter = request.GET.get('owner', '')
    if owner_filter:
        devices = devices.filter(owner=owner_filter)
    
    # Pagination
    items_per_page = int(request.GET.get('per_page', 25))
    page = int(request.GET.get('page', 1))
    total_items = devices.count()
    total_pages = (total_items + items_per_page - 1) // items_per_page
    
    if page < 1:
        page = 1
    if page > total_pages:
        page = total_pages
    
    start_idx = (page - 1) * items_per_page
    end_idx = start_idx + items_per_page
    paginated_devices = list(devices.order_by('-created_at')[start_idx:end_idx])
    
    # Get dropdown options for filters
    brands = DropdownOption.objects.filter(category='brand', is_active=True).values_list('name', flat=True).distinct()
    device_types = DropdownOption.objects.filter(category='device_type', is_active=True).values_list('name', flat=True).distinct()
    statuses = DropdownOption.objects.filter(category='status', is_active=True).values_list('name', flat=True).distinct()
    locations = DropdownOption.objects.filter(category='location', is_active=True).values_list('name', flat=True).distinct()
    owners = DropdownOption.objects.filter(category='owner', is_active=True).values_list('name', flat=True).distinct()
    
    context = {
        'devices': paginated_devices,
        'brands': brands,
        'device_types': device_types,
        'statuses': statuses,
        'locations': locations,
        'owners': owners,
        'search_query': search_query,
        'current_brand': brand_filter,
        'current_device_type': device_type_filter,
        'current_status': status_filter,
        'current_location': location_filter,
        'current_owner': owner_filter,
        'page': page,
        'total_pages': total_pages,
        'items_per_page': items_per_page,
        'total_items': total_items,
        'start_idx': start_idx + 1,
        'end_idx': min(end_idx, total_items),
        'is_admin': request.user.is_authenticated and getattr(request.user, 'role', 'readonly') == 'admin',
    }
    
    return render(request, 'inventory/inventory_list.html', context)


@login_required
def device_detail(request, device_id):
    """Device detail page with QR code and history"""
    device = get_object_or_404(Device, pk=device_id, deleted_at__isnull=True)
    
    # Get change history from system logs
    history = SystemLog.objects.filter(
        model_name='Device',
        object_id=device_id
    ).order_by('-timestamp')[:50]
    
    context = {
        'device': device,
        'history': history,
        'is_admin': getattr(request.user, 'role', 'readonly') == 'admin',
    }
    
    return render(request, 'inventory/device_detail.html', context)


@login_required
def device_create(request):
    """Add new device"""
    if not hasattr(request.user, 'is_admin') or not request.user.is_admin():
        messages.error(request, 'You do not have permission to add devices.')
        return redirect('inventory:inventory_list')
    
    if request.method == 'POST':
        data = request.POST
        
        try:
            device = Device.objects.create(
                hostname=data['hostname'],
                brand=data['brand'],
                device_type=data['device_type'],
                model=data.get('model'),
                serial_number=data.get('serial_number'),
                ip_address=data.get('ip_address') or None,
                customer=data.get('customer'),
                owner=data.get('owner', 'internal'),
                location=data.get('location'),
                status=data.get('status', 'active'),
                purchase_date=data.get('purchase_date') or None,
                warranty_expiry=data.get('warranty_expiry') or None,
                license_expiry=data.get('license_expiry') or None,
                contract_expiry=data.get('contract_expiry') or None,
                notes=data.get('notes'),
                created_by=request.user,
                updated_by=request.user,
            )
            
            SystemLog.objects.create(
                user=request.user,
                action='create',
                model_name='Device',
                object_id=device.id,
                description=f"Created device {device.hostname}",
                ip_address=request.META.get('REMOTE_ADDR')
            )
            
            messages.success(request, f'Device {device.hostname} added successfully!')
            return redirect('inventory:inventory_list')
        
        except Exception as e:
            messages.error(request, f'Error creating device: {str(e)}')
    
    # Get dropdown options
    brands = list(DropdownOption.objects.filter(category='brand', is_active=True).values_list('name', flat=True))
    device_types = list(DropdownOption.objects.filter(category='device_type', is_active=True).values_list('name', flat=True))
    statuses = list(DropdownOption.objects.filter(category='status', is_active=True).values_list('name', flat=True))
    locations = list(DropdownOption.objects.filter(category='location', is_active=True).values_list('name', flat=True))
    
    context = {
        'brands': brands,
        'device_types': device_types,
        'statuses': statuses,
        'locations': locations,
        'owners': ['internal', 'customer'],
    }
    
    return render(request, 'inventory/device_form.html', context)


@login_required
def device_update(request, device_id):
    """Update device"""
    if not hasattr(request.user, 'is_admin') or not request.user.is_admin():
        messages.error(request, 'You do not have permission to edit devices.')
        return redirect('inventory:inventory_list')
    
    device = get_object_or_404(Device, pk=device_id, deleted_at__isnull=True)
    
    if request.method == 'POST':
        data = request.POST
        changes = {}
        
        # Track changes
        fields_to_check = [
            'hostname', 'brand', 'device_type', 'model', 'serial_number',
            'ip_address', 'customer', 'owner', 'location', 'status',
            'purchase_date', 'warranty_expiry', 'license_expiry', 'contract_expiry', 'notes'
        ]
        
        for field in fields_to_check:
            old_value = getattr(device, field)
            new_value = data.get(field)
            
            # Handle date fields
            if field in ['purchase_date', 'warranty_expiry', 'license_expiry', 'contract_expiry']:
                if new_value == '':
                    new_value = None
            
            if str(old_value) != str(new_value):
                changes[field] = {'old': str(old_value), 'new': str(new_value)}
                setattr(device, field, new_value if new_value != '' else None)
        
        device.updated_by = request.user
        device.save()
        
        if changes:
            SystemLog.objects.create(
                user=request.user,
                action='update',
                model_name='Device',
                object_id=device.id,
                description=f"Updated device {device.hostname}",
                changes=changes,
                ip_address=request.META.get('REMOTE_ADDR')
            )
        
        messages.success(request, f'Device {device.hostname} updated successfully!')
        return redirect('inventory:device_detail', device_id=device.id)
    
    # Get dropdown options
    brands = list(DropdownOption.objects.filter(category='brand', is_active=True).values_list('name', flat=True))
    device_types = list(DropdownOption.objects.filter(category='device_type', is_active=True).values_list('name', flat=True))
    statuses = list(DropdownOption.objects.filter(category='status', is_active=True).values_list('name', flat=True))
    locations = list(DropdownOption.objects.filter(category='location', is_active=True).values_list('name', flat=True))
    
    context = {
        'device': device,
        'brands': brands,
        'device_types': device_types,
        'statuses': statuses,
        'locations': locations,
        'owners': ['internal', 'customer'],
    }
    
    return render(request, 'inventory/device_form.html', context)


@login_required
def device_delete(request, device_id):
    """Soft delete device"""
    if not hasattr(request.user, 'is_admin') or not request.user.is_admin():
        messages.error(request, 'You do not have permission to delete devices.')
        return redirect('inventory:inventory_list')
    
    device = get_object_or_404(Device, pk=device_id, deleted_at__isnull=True)
    hostname = device.hostname
    device_id_temp = device.id
    
    # Soft delete
    device.delete()
    
    SystemLog.objects.create(
        user=request.user,
        action='delete',
        model_name='Device',
        object_id=device_id_temp,
        description=f"Soft deleted device {hostname}",
        ip_address=request.META.get('REMOTE_ADDR')
    )
    
    messages.success(request, f'Device {hostname} moved to archive.')
    return redirect('inventory:inventory_list')


@login_required
def bulk_action(request):
    """Handle bulk actions (update status, soft delete)"""
    if not hasattr(request.user, 'is_admin') or not request.user.is_admin():
        messages.error(request, 'You do not have permission to perform bulk actions.')
        return redirect('inventory:inventory_list')
    
    if request.method == 'POST':
        data = json.loads(request.body)
        action_type = data.get('action')
        device_ids = data.get('device_ids', [])
        
        if not device_ids:
            return JsonResponse({'success': False, 'message': 'No devices selected'})
        
        devices = Device.objects.filter(id__in=device_ids, deleted_at__isnull=True)
        
        if action_type == 'delete':
            count = devices.count()
            for device in devices:
                device.delete()
                SystemLog.objects.create(
                    user=request.user,
                    action='bulk_delete',
                    model_name='Device',
                    object_id=device.id,
                    description=f"Bulk deleted device {device.hostname}",
                    ip_address=request.META.get('REMOTE_ADDR')
                )
            return JsonResponse({'success': True, 'message': f'{count} devices archived'})
        
        elif action_type == 'update_status':
            new_status = data.get('status')
            count = devices.count()
            for device in devices:
                old_status = device.status
                device.status = new_status
                device.updated_by = request.user
                device.save()
                SystemLog.objects.create(
                    user=request.user,
                    action='bulk_update',
                    model_name='Device',
                    object_id=device.id,
                    description=f"Bulk updated status from {old_status} to {new_status} for {device.hostname}",
                    changes={'status': {'old': old_status, 'new': new_status}},
                    ip_address=request.META.get('REMOTE_ADDR')
                )
            return JsonResponse({'success': True, 'message': f'{count} devices updated to {new_status}'})
    
    return JsonResponse({'success': False, 'message': 'Invalid request'})


@login_required
def export_excel(request):
    """Export filtered inventory to Excel"""
    # Apply same filters as inventory_list
    devices = Device.objects.filter(deleted_at__isnull=True)
    
    search_query = request.GET.get('search', '')
    if search_query:
        devices = devices.filter(
            Q(hostname__icontains=search_query) |
            Q(brand__icontains=search_query) |
            Q(device_type__icontains=search_query) |
            Q(model__icontains=search_query) |
            Q(serial_number__icontains=search_query) |
            Q(ip_address__icontains=search_query) |
            Q(customer__icontains=search_query) |
            Q(location__icontains=search_query)
        )
    
    brand_filter = request.GET.get('brand', '')
    if brand_filter:
        devices = devices.filter(brand=brand_filter)
    
    device_type_filter = request.GET.get('device_type', '')
    if device_type_filter:
        devices = devices.filter(device_type=device_type_filter)
    
    status_filter = request.GET.get('status', '')
    if status_filter:
        devices = devices.filter(status=status_filter)
    
    location_filter = request.GET.get('location', '')
    if location_filter:
        devices = devices.filter(location=location_filter)
    
    owner_filter = request.GET.get('owner', '')
    if owner_filter:
        devices = devices.filter(owner=owner_filter)
    
    # Create Excel workbook
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Inventory"
    
    # Headers
    headers = [
        'Hostname', 'Brand', 'Type', 'Model', 'Serial Number', 'IP Address',
        'Customer', 'Owner', 'Location', 'Status', 'Purchase Date',
        'Warranty Expiry', 'License Expiry', 'Contract Expiry', 'Notes'
    ]
    ws.append(headers)
    
    # Data
    for device in devices:
        ws.append([
            device.hostname,
            device.brand,
            device.device_type,
            device.model or '',
            device.serial_number or '',
            device.ip_address or '',
            device.customer or '',
            device.owner,
            device.location or '',
            device.status,
            str(device.purchase_date) if device.purchase_date else '',
            str(device.warranty_expiry) if device.warranty_expiry else '',
            str(device.license_expiry) if device.license_expiry else '',
            str(device.contract_expiry) if device.contract_expiry else '',
            device.notes or ''
        ])
    
    # Export
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    
    response = HttpResponse(
        buffer.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="inventory_export.xlsx"'
    
    return response


def public_device_view(request, device_id):
    """Public view for QR code scanning (no login required)"""
    try:
        device = Device.objects.get(pk=device_id, deleted_at__isnull=True)
    except Device.DoesNotExist:
        return render(request, 'inventory/public_not_found.html')
    
    context = {'device': device}
    return render(request, 'inventory/public_device.html', context)

from django.db import models
import qrcode
from io import BytesIO
from django.core.files.base import ContentFile
import os


class DropdownOption(models.Model):
    """Manage dropdown options for Brand, Type, Customer, Owner, Location"""
    CATEGORY_CHOICES = [
        ('brand', 'Brand'),
        ('device_type', 'Device Type'),
        ('customer', 'Customer'),
        ('owner', 'Owner'),
        ('location', 'Location'),
        ('status', 'Status'),
    ]
    
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'dropdown_options'
        unique_together = ['category', 'name']
        ordering = ['category', 'name']
    
    def __str__(self):
        return f"{self.get_category_display()}: {self.name}"


class Device(models.Model):
    """Main inventory device model"""
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('maintenance', 'Maintenance'),
        ('retired', 'Retired'),
        ('disposed', 'Disposed'),
    ]
    
    OWNER_CHOICES = [
        ('internal', 'Internal'),
        ('customer', 'Customer'),
    ]
    
    # Basic Info
    hostname = models.CharField(max_length=100, unique=True)
    brand = models.CharField(max_length=100)
    device_type = models.CharField(max_length=50)  # FW, Switch, Router, etc
    model = models.CharField(max_length=100, blank=True, null=True)
    serial_number = models.CharField(max_length=100, blank=True, null=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    
    # Ownership
    customer = models.CharField(max_length=100, blank=True, null=True)
    owner = models.CharField(max_length=20, choices=OWNER_CHOICES, default='internal')
    location = models.CharField(max_length=100, blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    
    # Dates
    purchase_date = models.DateField(blank=True, null=True)
    warranty_expiry = models.DateField(blank=True, null=True)
    license_expiry = models.DateField(blank=True, null=True)
    contract_expiry = models.DateField(blank=True, null=True)
    
    # Notes
    notes = models.TextField(blank=True, null=True)
    
    # QR Code
    qr_code = models.ImageField(upload_to='qr_codes/', blank=True, null=True)
    
    # Soft Delete
    deleted_at = models.DateTimeField(blank=True, null=True)
    
    # Audit
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, related_name='created_devices', null=True)
    updated_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, related_name='updated_devices', null=True)
    
    class Meta:
        db_table = 'devices'
        ordering = ['-created_at']
    
    def __str__(self):
        return self.hostname
    
    def save(self, *args, **kwargs):
        # Generate QR Code on creation or if hostname changes
        generate_qr = False
        if not self.pk:  # New object
            generate_qr = True
        else:
            # Check if hostname changed
            try:
                old_instance = Device.objects.get(pk=self.pk)
                if old_instance.hostname != self.hostname:
                    generate_qr = True
            except Device.DoesNotExist:
                generate_qr = True
        
        super().save(*args, **kwargs)
        
        if generate_qr:
            self.generate_qr_code()
    
    def generate_qr_code(self):
        """Generate QR Code for device with public URL"""
        # Create QR code instance
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        
        # Public URL (no login required) - will be handled by a special view
        public_url = f"/inventory/public/{self.id}/"
        qr.add_data(public_url)
        qr.make(fit=True)
        
        # Create image
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Save to BytesIO
        buffer = BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)
        
        # Save to model
        filename = f"qr_{self.hostname}_{self.id}.png"
        self.qr_code.save(filename, ContentFile(buffer.getvalue()), save=True)
    
    def get_days_until_expiry(self, expiry_type='license'):
        """Calculate days until expiry"""
        from datetime import date
        today = date.today()
        
        if expiry_type == 'license':
            expiry_date = self.license_expiry
        elif expiry_type == 'contract':
            expiry_date = self.contract_expiry
        elif expiry_type == 'warranty':
            expiry_date = self.warranty_expiry
        else:
            return None
        
        if not expiry_date:
            return None
        
        delta = expiry_date - today
        return delta.days
    
    def is_deleted(self):
        return self.deleted_at is not None
    
    def delete(self, using=None, keep_parents=False):
        """Soft delete"""
        from django.utils import timezone
        self.deleted_at = timezone.now()
        self.save()

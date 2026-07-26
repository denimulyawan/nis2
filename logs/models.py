from django.db import models


class SystemLog(models.Model):
    """Audit trail for all system changes"""
    ACTION_CHOICES = [
        ('create', 'Create'),
        ('update', 'Update'),
        ('delete', 'Delete (Soft)'),
        ('login', 'Login'),
        ('logout', 'Logout'),
        ('bulk_update', 'Bulk Update'),
        ('bulk_delete', 'Bulk Delete'),
    ]
    
    user = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    model_name = models.CharField(max_length=100)  # e.g., 'Device'
    object_id = models.PositiveIntegerField(null=True, blank=True)
    description = models.TextField()
    changes = models.JSONField(blank=True, null=True)  # Store old and new values: {'field': {'old': x, 'new': y}}
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'system_logs'
        ordering = ['-timestamp']
    
    def __str__(self):
        return f"{self.user.username if self.user else 'System'} - {self.action} - {self.model_name} - {self.timestamp}"


class Alert(models.Model):
    """Active alerts for expiry notifications"""
    ALERT_TYPE_CHOICES = [
        ('license', 'License Expiry'),
        ('contract', 'Contract Expiry'),
        ('warranty', 'Warranty Expiry'),
    ]
    
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('acknowledged', 'Acknowledged'),
        ('resolved', 'Resolved'),
    ]
    
    device = models.ForeignKey('inventory.Device', on_delete=models.CASCADE, related_name='alerts')
    alert_type = models.CharField(max_length=20, choices=ALERT_TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    days_remaining = models.IntegerField()
    message = models.TextField()
    email_sent = models.BooleanField(default=False)
    email_sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    acknowledged_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True)
    
    class Meta:
        db_table = 'alerts'
        ordering = ['days_remaining']
    
    def __str__(self):
        return f"{self.device.hostname} - {self.get_alert_type_display()} - {self.days_remaining} days"

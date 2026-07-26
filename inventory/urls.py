from django.urls import path
from . import views

app_name = 'inventory'

urlpatterns = [
    path('', views.inventory_list, name='inventory_list'),
    path('<int:device_id>/', views.device_detail, name='device_detail'),
    path('create/', views.device_create, name='device_create'),
    path('<int:device_id>/update/', views.device_update, name='device_update'),
    path('<int:device_id>/delete/', views.device_delete, name='device_delete'),
    path('bulk-action/', views.bulk_action, name='bulk_action'),
    path('export-excel/', views.export_excel, name='export_excel'),
    path('public/<int:device_id>/', views.public_device_view, name='public_device'),
]
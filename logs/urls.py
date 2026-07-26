from django.urls import path
from . import views

app_name = 'logs'

urlpatterns = [
    path('system/', views.logs_list, name='logs_list'),
    path('alerts/', views.alerts_list, name='alerts_list'),
]
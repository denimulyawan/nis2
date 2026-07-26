from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import send_mail
from django.conf import settings
from django.utils.crypto import get_random_string
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.urls import reverse
from .models import User
from logs.models import SystemLog


def login_view(request):
    """Login page"""
    if request.user.is_authenticated:
        return redirect('dashboard:dashboard')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            login(request, user)
            # Log the action
            SystemLog.objects.create(
                user=user,
                action='login',
                model_name='User',
                description=f"User {user.username} logged in",
                ip_address=request.META.get('REMOTE_ADDR')
            )
            messages.success(request, f'Welcome back, {user.username}!')
            return redirect('dashboard:dashboard')
        else:
            messages.error(request, 'Invalid username or password.')
    
    return render(request, 'accounts/login.html')


def logout_view(request):
    """Logout"""
    if request.user.is_authenticated:
        SystemLog.objects.create(
            user=request.user,
            action='logout',
            model_name='User',
            description=f"User {request.user.username} logged out",
            ip_address=request.META.get('REMOTE_ADDR')
        )
        logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('accounts:login')


def forgot_password(request):
    """Forgot password - send reset link"""
    if request.method == 'POST':
        email = request.POST.get('email')
        try:
            user = User.objects.get(email=email)
            
            # Generate token
            token = default_token_generator.make_token(user)
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            
            # Create reset link
            reset_link = request.build_absolute_uri(
                reverse('accounts:reset_password', kwargs={'uidb64': uid, 'token': token})
            )
            
            # Send email (only if EMAIL_HOST_USER is configured)
            if settings.EMAIL_HOST_USER:
                send_mail(
                    subject='Password Reset Request',
                    message=f'Click the link below to reset your password:\n\n{reset_link}\n\nIf you did not request this, please ignore this email.',
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[email],
                    fail_silently=False,
                )
                messages.success(request, f'Password reset link sent to {email}')
            else:
                # For development, show the link
                messages.info(request, f'Email not configured. Reset link: {reset_link}')
            
            SystemLog.objects.create(
                user=user,
                action='update',
                model_name='User',
                description=f"Password reset requested for {email}",
                ip_address=request.META.get('REMOTE_ADDR')
            )
            
        except User.DoesNotExist:
            messages.info(request, 'If that email exists, a reset link has been sent.')
        
        return redirect('accounts:login')
    
    return render(request, 'accounts/forgot_password.html')


def reset_password(request, uidb64, token):
    """Reset password with token"""
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None
    
    if user is not None and default_token_generator.check_token(user, token):
        if request.method == 'POST':
            new_password = request.POST.get('new_password')
            confirm_password = request.POST.get('confirm_password')
            
            if new_password != confirm_password:
                messages.error(request, 'Passwords do not match.')
            elif len(new_password) < 8:
                messages.error(request, 'Password must be at least 8 characters.')
            else:
                user.set_password(new_password)
                user.save()
                messages.success(request, 'Password updated successfully. Please login.')
                SystemLog.objects.create(
                    user=user,
                    action='update',
                    model_name='User',
                    description=f"Password reset completed for {user.username}",
                    ip_address=request.META.get('REMOTE_ADDR')
                )
                return redirect('accounts:login')
        
        return render(request, 'accounts/reset_password.html', {'user': user})
    else:
        messages.error(request, 'Invalid or expired reset link.')
        return redirect('accounts:forgot_password')

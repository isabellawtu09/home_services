from functools import wraps
from django.shortcuts import render, redirect
from django.http import HttpResponseForbidden

def role_required(allowed_role):
    """
    allowed_role: 'client' or 'provider'
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            user_id = request.session.get('user_id')
            is_freelancer = request.session.get('is_freelancer')

            if not user_id:
                return redirect('authentication')

            if allowed_role == 'provider' and not is_freelancer:
                return HttpResponseForbidden("Access denied: Providers only.")
            if allowed_role == 'client' and is_freelancer:
                return HttpResponseForbidden("Access denied: Clients only.")

            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator

# Public pages
def home(request):
    return render(request, 'home.html')

def authentication(request):
    return render(request, 'authentication.html')

def logout_view(request):
    request.session.flush()
    return redirect('home')

# Client-only pages
@role_required('client')
def client_dashboard(request):
    return render(request, 'clientdashboard.html')

@role_required('client')
def search_services(request):
    return render(request, 'searchservices.html')

@role_required('client')
def booking_request(request, service_id):
    return render(request, 'bookingrequest.html')

@role_required('client')
def payment(request, booking_id):
    return render(request, 'payment.html')

@role_required('client')
def review(request, booking_id):
    return render(request, 'review.html')

# Provider-only pages
@role_required('provider')
def provider_dashboard(request):
    return render(request, 'providerdashboard.html')

@role_required('provider')
def manage_profile(request):
    return render(request, 'manageprofile.html')

@role_required('provider')
def assigned_bookings(request):
    return render(request, 'assignedbookings.html')

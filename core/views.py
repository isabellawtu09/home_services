from functools import wraps
from decimal import Decimal, InvalidOperation
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponseForbidden
from django.contrib.auth.hashers import make_password, check_password
from django.contrib import messages
from .models import User, Service, Availability, PaymentMethod, Booking, Review, Transaction
from django.db.models import Q, Avg, Sum
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.http import url_has_allowed_host_and_scheme
from django import forms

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
    if request.method == 'POST':
        action = request.POST.get('action')  # 'login' or 'register'
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')

        if action == 'register':
            first_name = request.POST.get('first_name', '').strip()
            last_name = request.POST.get('last_name', '').strip()
            phone_num = request.POST.get('phone_num', '').strip()
            zip_code = request.POST.get('zip_code', '').strip()
            account_type = request.POST.get('account_type', 'client')
            is_freelancer = (account_type == 'provider')

            if not email or not password or not first_name:
                messages.error(request, 'Please fill in all required fields.')
                return render(request, 'authentication.html')

            if User.objects.filter(email=email).exists():
                messages.error(request, 'An account with this email already exists.')
                return render(request, 'authentication.html')

            user = User.objects.create(
                first_name=first_name,
                last_name=last_name,
                email=email,
                password=make_password(password),
                phone_num=phone_num,
                zip_code=zip_code,
                is_freelancer=is_freelancer,
            )

            # Log the new user in immediately
            request.session['user_id'] = user.user_id
            request.session['is_freelancer'] = user.is_freelancer
            return redirect('provider_dashboard' if user.is_freelancer else 'client_dashboard')

        elif action == 'login':
            try:
                user = User.objects.get(email=email)
            except User.DoesNotExist:
                messages.error(request, 'Invalid email or password.')
                return render(request, 'authentication.html')

            if check_password(password, user.password):
                request.session['user_id'] = user.user_id
                request.session['is_freelancer'] = user.is_freelancer
                return redirect('provider_dashboard' if user.is_freelancer else 'client_dashboard')
            else:
                messages.error(request, 'Invalid email or password.')

    return render(request, 'authentication.html')

def logout_view(request):
    request.session.flush()
    return redirect('home')

# Client-only pages
@role_required('client')
def client_dashboard(request):
    client = get_object_or_404(User, user_id=request.session['user_id'])

    if request.method == 'POST':
        action = request.POST.get('action')
        booking_id = request.POST.get('booking_id')

        if action == 'cancel':
            booking = get_object_or_404(Booking, booking_id=booking_id, client=client)
            if booking.status in ['Pending', 'Accepted']:
                booking.status = 'Cancelled'
                booking.save()
                messages.success(request, 'Booking cancelled.')
            else:
                messages.error(request, 'Completed or already cancelled bookings cannot be cancelled.')
        return redirect('client_dashboard')

    bookings = Booking.objects.filter(client=client).select_related(
        'freelancer', 'service'
    ).order_by('-start_time')

    context = {
        'client': client,
        'bookings': bookings,
    }
    return render(request, 'clientdashboard.html', context)


@role_required('client')
def search_services(request):
    service_type = request.GET.get('service_type', '').strip()
    location = request.GET.get('location', '').strip()
    radius = request.GET.get('radius', '').strip()

    services = Service.objects.select_related('freelancer').annotate(
        avg_rating=Avg('freelancer__reviews_received__rating')
    )

    if service_type:
        services = services.filter(service_name__icontains=service_type)
    if location:
        services = services.filter(
            Q(service_area__icontains=location) | Q(freelancer__zip_code__icontains=location)
        )

    context = {
        'services': services,
        'service_type': service_type,
        'location': location,
        'radius': radius,
    }
    return render(request, 'searchservices.html', context)


@role_required('client')
def booking_request(request, service_id):
    client = get_object_or_404(User, user_id=request.session['user_id'])
    service = get_object_or_404(Service.objects.select_related('freelancer'), service_id=service_id)
    availabilities = Availability.objects.filter(freelancer=service.freelancer).order_by('start_time')

    if request.method == 'POST':
        start_time = parse_datetime(request.POST.get('start_time', ''))
        end_time = parse_datetime(request.POST.get('end_time', ''))

        if not start_time or not end_time:
            messages.error(request, 'Please select both a valid start time and end time.')
            return redirect('booking_request', service_id=service_id)

        # Make datetimes timezone-aware if USE_TZ is enabled
        if timezone.is_naive(start_time):
            start_time = timezone.make_aware(start_time)
        if timezone.is_naive(end_time):
            end_time = timezone.make_aware(end_time)

        if start_time <= timezone.now():
            messages.error(request, 'Booking date and time must be in the future.')
            return redirect('booking_request', service_id=service_id)

        if end_time <= start_time:
            messages.error(request, 'End time must be after start time.')
            return redirect('booking_request', service_id=service_id)

        Booking.objects.create(
            client=client,
            freelancer=service.freelancer,
            service=service,
            start_time=start_time,
            end_time=end_time,
            agreed_price=service.price,
            status='Pending',
        )
        messages.success(request, 'Booking request submitted!')
        return redirect('client_dashboard')

    context = {
        'service': service,
        'availabilities': availabilities,
    }
    return render(request, 'bookingrequest.html', context)

@role_required('client')
def payment(request, booking_id):
    client = get_object_or_404(User, user_id=request.session['user_id'])
    booking = get_object_or_404(
        Booking.objects.select_related('freelancer', 'service'),
        booking_id=booking_id,
        client=client,
    )

    if Transaction.objects.filter(booking=booking, status='Completed').exists():
        messages.info(request, 'This booking has already been paid.')
        return redirect('client_dashboard')

    if booking.status not in ['Accepted', 'Completed']:
        messages.error(request, 'You can only pay for bookings the provider has accepted.')
        return redirect('client_dashboard')

    base_amount = booking.agreed_price
    platform_fee = (base_amount * Decimal('0.10')).quantize(Decimal('0.01'))
    total_amount = base_amount + platform_fee
    saved_methods = PaymentMethod.objects.filter(user=client)

    if request.method == 'POST':
        payment_method_id = request.POST.get('payment_method_id')

        if payment_method_id == 'new':
            card_type = request.POST.get('card_type', 'Card').strip()
            card_number = request.POST.get('card_number', '').replace(' ', '').replace('-', '')
            if not card_number.isdigit() or not 13 <= len(card_number) <= 19:
                messages.error(request, 'Please enter a valid card number.')
                return redirect('payment', booking_id=booking_id)

            # Only the last 4 digits are kept; the full card number is never stored
            pm = PaymentMethod.objects.create(
                user=client,
                type=card_type,
                processor_token=f"tok_{card_number[-4:]}",
            )
        elif payment_method_id and payment_method_id.isdigit():
            pm = get_object_or_404(PaymentMethod, payment_m_id=payment_method_id, user=client)
        else:
            messages.error(request, 'Please choose a payment method.')
            return redirect('payment', booking_id=booking_id)

        Transaction.objects.create(
            booking=booking,
            amount=total_amount,
            platform_fee=platform_fee,
            status='Completed',
            payer_payment_m=pm,
            # Provider's payout method if they have one (none can be added yet)
            payout_payment_m=PaymentMethod.objects.filter(user=booking.freelancer).first(),
        )
        messages.success(request, f'Payment of ${total_amount} completed!')
        return redirect('client_dashboard')

    context = {
        'booking': booking,
        'saved_methods': saved_methods,
        'base_amount': base_amount,
        'platform_fee': platform_fee,
        'total_amount': total_amount,
    }
    return render(request, 'payment.html', context)


@role_required('client')
def review(request, booking_id):
    client = get_object_or_404(User, user_id=request.session['user_id'])
    booking = get_object_or_404(
        Booking.objects.select_related('freelancer', 'service'),
        booking_id=booking_id,
        client=client,
    )

    if booking.status != 'Completed':
        messages.error(request, 'You can only review completed bookings.')
        return redirect('client_dashboard')

    if Review.objects.filter(booking=booking).exists():
        messages.info(request, 'You have already reviewed this booking.')
        return redirect('client_dashboard')

    if request.method == 'POST':
        try:
            rating = int(request.POST.get('rating', 0))
            if rating < 1 or rating > 5:
                raise ValueError
        except ValueError:
            messages.error(request, 'Please select a rating between 1 and 5.')
            return redirect('review', booking_id=booking_id)

        comment = request.POST.get('comment', '').strip()

        Review.objects.create(
            booking=booking,
            reviewer=client,
            reviewee=booking.freelancer,
            rating=rating,
            comment=comment,
        )
        messages.success(request, 'Thank you for your review!')
        return redirect('client_dashboard')

    context = {
        'booking': booking,
    }
    return render(request, 'review.html', context)

# Provider-only pages
@role_required('provider')
def provider_dashboard(request):
    provider = get_object_or_404(User, user_id=request.session['user_id'])

    pending_count = Booking.objects.filter(freelancer=provider, status='Pending').count()
    upcoming_jobs = Booking.objects.filter(
        freelancer=provider, status='Accepted'
    ).select_related('client', 'service').order_by('start_time')

    earnings = Transaction.objects.filter(
        booking__freelancer=provider, status='Completed'
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    avg_rating = Review.objects.filter(
        reviewee=provider
    ).aggregate(avg=Avg('rating'))['avg'] or 0

    context = {
        'provider': provider,
        'pending_count': pending_count,
        'upcoming_jobs': upcoming_jobs,
        'total_earnings': earnings,
        'avg_rating': round(avg_rating, 2),
    }
    return render(request, 'providerdashboard.html', context)


@role_required('provider')
def manage_profile(request):
    provider = get_object_or_404(User, user_id=request.session['user_id'])

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'update_profile':
            provider.first_name = request.POST.get('first_name', provider.first_name).strip()
            provider.last_name = request.POST.get('last_name', provider.last_name).strip()
            provider.phone_num = request.POST.get('phone_num', provider.phone_num).strip()
            provider.zip_code = request.POST.get('zip_code', provider.zip_code).strip()
            provider.save()
            messages.success(request, 'Profile updated.')

        elif action == 'add_service':
            service_name = request.POST.get('service_name', '').strip()
            price_unit = request.POST.get('price_unit', 'per hour').strip()
            service_area = request.POST.get('service_area', '').strip()
            try:
                price = Decimal(request.POST.get('price', '0'))
                if price <= 0:
                    raise InvalidOperation
            except InvalidOperation:
                messages.error(request, 'Rate must be a positive number.')
                return redirect('manage_profile')

            Service.objects.create(
                freelancer=provider,
                service_name=service_name,
                price=price,
                price_unit=price_unit,
                service_area=service_area,
            )
            messages.success(request, 'Service added.')

        elif action == 'delete_service':
            service_id = request.POST.get('service_id')
            Service.objects.filter(service_id=service_id, freelancer=provider).delete()
            messages.success(request, 'Service removed.')

        elif action == 'add_availability':
            day_of_week = request.POST.get('day_of_week', '').strip()
            start_time = parse_datetime(request.POST.get('start_time', ''))
            end_time = parse_datetime(request.POST.get('end_time', ''))

            if not start_time or not end_time or end_time <= start_time:
                messages.error(request, 'End time must be after start time.')
                return redirect('manage_profile')

            Availability.objects.create(
                freelancer=provider,
                day_of_week=day_of_week,
                start_time=start_time,
                end_time=end_time,
            )
            messages.success(request, 'Availability slot added.')

        elif action == 'delete_availability':
            avail_id = request.POST.get('availability_id')
            Availability.objects.filter(availability_id=avail_id, freelancer=provider).delete()
            messages.success(request, 'Availability slot removed.')

        return redirect('manage_profile')

    context = {
        'provider': provider,
        'services': Service.objects.filter(freelancer=provider),
        'availabilities': Availability.objects.filter(freelancer=provider).order_by('start_time'),
    }
    return render(request, 'manageprofile.html', context)


@role_required('provider')
def assigned_bookings(request):
    provider = get_object_or_404(User, user_id=request.session['user_id'])

    if request.method == 'POST':
        booking_id = request.POST.get('booking_id')
        action = request.POST.get('action')
        booking = get_object_or_404(Booking, booking_id=booking_id, freelancer=provider)

        if action == 'accept' and booking.status == 'Pending':
            booking.status = 'Accepted'
            booking.save()
            messages.success(request, 'Booking accepted.')
        elif action == 'decline' and booking.status == 'Pending':
            booking.status = 'Declined'
            booking.save()
            messages.success(request, 'Booking declined.')
        elif action == 'complete' and booking.status == 'Accepted':
            booking.status = 'Completed'
            booking.save()
            messages.success(request, 'Booking marked as completed.')

        return redirect('assigned_bookings')

    bookings = Booking.objects.filter(freelancer=provider).select_related('client', 'service').order_by('start_time')
    context = {
        'pending_bookings': bookings.filter(status='Pending'),
        'upcoming_bookings': bookings.filter(status='Accepted'),
        'completed_bookings': bookings.filter(status='Completed'),
    }
    return render(request, 'assignedbookings.html', context)


# Profile picture upload (clients and providers)
class ProfilePictureForm(forms.Form):
    picture = forms.ImageField()  # Pillow checks that the file is a real image

MAX_PICTURE_SIZE = 5 * 1024 * 1024  # 5 MB


def profile_picture(request):
    user_id = request.session.get('user_id')
    if not user_id:
        return redirect('authentication')
    user = get_object_or_404(User, user_id=user_id)

    # Send the user back to the page they came from (only if it's on our site)
    next_url = request.POST.get('next', '')
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = 'provider_dashboard' if user.is_freelancer else 'client_dashboard'

    if request.method != 'POST':
        return redirect(next_url)

    if request.POST.get('action') == 'remove':
        if user.profile_picture:
            user.profile_picture.delete(save=False)
            user.profile_picture = None
            user.save()
        messages.success(request, 'Profile picture removed.')
        return redirect(next_url)

    form = ProfilePictureForm(request.POST, request.FILES)
    if not form.is_valid():
        messages.error(request, 'Please choose a valid image file (JPG, PNG, GIF or WebP).')
        return redirect(next_url)

    picture = form.cleaned_data['picture']
    if picture.size > MAX_PICTURE_SIZE:
        messages.error(request, 'That image is too large. Please choose one under 5 MB.')
        return redirect(next_url)

    if user.profile_picture:
        user.profile_picture.delete(save=False)  # don't leave old files behind
    user.profile_picture = picture
    user.save()
    messages.success(request, 'Profile picture updated.')
    return redirect(next_url)

from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('auth/', views.authentication, name='authentication'),
    path('logout/', views.logout_view, name='logout'),  # <-- Add this line
    path('client/dashboard/', views.client_dashboard, name='client_dashboard'),
    path('services/search/', views.search_services, name='search_services'),
    path('bookings/new/<int:service_id>/', views.booking_request, name='booking_request'),
    path('payments/<int:booking_id>/', views.payment, name='payment'),
    path('reviews/<int:booking_id>/', views.review, name='review'),
    path('provider/dashboard/', views.provider_dashboard, name='provider_dashboard'),
    path('provider/profile/', views.manage_profile, name='manage_profile'),
    path('provider/bookings/', views.assigned_bookings, name='assigned_bookings'),
    path('profile/picture/', views.profile_picture, name='profile_picture'),
]
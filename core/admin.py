from django.contrib import admin
from .models import User, Service, Availability, PaymentMethod, Booking, Review, Transaction

# Register your models here.
admin.site.register(User)
admin.site.register(Service)
admin.site.register(Availability)
admin.site.register(PaymentMethod)
admin.site.register(Booking)
admin.site.register(Review)
admin.site.register(Transaction)
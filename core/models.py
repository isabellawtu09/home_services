from django.db import models

# Create your models here.
from django.db import models

class User(models.Model):
    user_id = models.AutoField(primary_key=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255)  # Store hashed passwords (make_password)
    phone_num = models.CharField(max_length=20)
    zip_code = models.CharField(max_length=10, db_column='ZIP')
    # 0 = Not started, 1 = In progress, 2 = Verified/Done
    identity_verified = models.IntegerField(default=0)
    background_status = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    is_freelancer = models.BooleanField(default=False)
    profile_picture = models.ImageField(upload_to='profile_pictures/', blank=True, null=True)

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

class Service(models.Model):
    service_id = models.AutoField(primary_key=True)
    freelancer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='services')
    service_name = models.CharField(max_length=150)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    price_unit = models.CharField(max_length=50)  # e.g., "per hour", "flat"
    service_area = models.CharField(max_length=150)

class Availability(models.Model):
    availability_id = models.AutoField(primary_key=True)
    freelancer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='availabilities')
    day_of_week = models.CharField(max_length=20)
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()

class PaymentMethod(models.Model):
    payment_m_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='payment_methods')
    type = models.CharField(max_length=50)  # e.g., "Credit Card", "Bank"
    processor_token = models.CharField(max_length=255)  # Never store raw card numbers

class Booking(models.Model):
    booking_id = models.AutoField(primary_key=True)
    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name='client_bookings')
    freelancer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='freelancer_bookings')
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name='bookings')
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    agreed_price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=50, default='Pending')  # Pending, Accepted, Declined, Completed, Cancelled

class Review(models.Model):
    review_id = models.AutoField(primary_key=True)
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name='review')  # 1:1
    reviewer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews_written')
    reviewee = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews_received')
    rating = models.IntegerField()  # 1 to 5
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class Transaction(models.Model):
    transaction_id = models.AutoField(primary_key=True)
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name='transaction')  # 1:1
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    platform_fee = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=50, default='Pending')
    payer_payment_m = models.ForeignKey(PaymentMethod, on_delete=models.PROTECT, related_name='outgoing_transactions')
    # Optional for now: providers can't add payout methods yet
    payout_payment_m = models.ForeignKey(PaymentMethod, on_delete=models.PROTECT, related_name='incoming_transactions', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
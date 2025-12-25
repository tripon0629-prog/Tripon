from django.db import models
# from django.contrib.auth.models import User
from django.contrib.auth.models import AbstractUser, BaseUserManager 
from django.utils import timezone
from datetime import timedelta
from django.conf import settings
from django.core.exceptions import ValidationError


class Resort(models.Model):
    name = models.CharField(max_length=100)
    location = models.CharField(max_length=255)
    description = models.TextField()

    price_per_guest = models.DecimalField(
        max_digits=8, decimal_places=2,
        help_text="Adult price (8+ years)"
    )

    child_price = models.DecimalField(
        max_digits=8, decimal_places=2,
        default=0,
        help_text="Child price (3–8 years)"
    )

    image = models.ImageField(upload_to='resort_images/', blank=True, null=True)

    address = models.TextField(blank=True, null=True)
    latitude = models.FloatField(blank=True, null=True)
    longitude = models.FloatField(blank=True, null=True)

    def __str__(self):
        return self.name

STATUS_CHOICES = [
    ('Pending', 'Pending'),
    ('Paid', 'Paid'),
    ('Cancelled', 'Cancelled'),
]


class Booking(models.Model):

    # ================= RELATIONS =================
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bookings"
    )

    resort = models.ForeignKey(
        "Resort",
        on_delete=models.CASCADE,
        related_name="bookings"
    )

    package = models.ForeignKey(
        "Package",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="bookings"
    )

    # ================= GUEST DETAILS =================
    guest_name = models.CharField(max_length=100)
    guest_email = models.EmailField()
    guest_phone = models.CharField(max_length=15)

    visiting_date = models.DateField()

    # 👇 SPLIT COUNTS (USER INPUT)
    adults = models.PositiveIntegerField(default=1)
    children = models.PositiveIntegerField(default=0)

    # 👇 DERIVED VALUE (IMPORTANT)
    guests = models.PositiveIntegerField(
        help_text="Total guests = adults + children"
    )

    # ================= PRICING =================
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    advance_paid = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    pending_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    # ================= PAYMENT =================
    booking_status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default="Pending"
    )

    payment_status = models.CharField(
        max_length=10,
        default="Pending"
    )

    razorpay_order_id = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    # ================= VERIFICATION =================
    qr_code = models.ImageField(
        upload_to="qr_codes/",
        blank=True,
        null=True
    )

    checkin_verified = models.BooleanField(default=False)

    # ================= META =================
    created_at = models.DateTimeField(auto_now_add=True)

    # ================= SAFETY =================
    def save(self, *args, **kwargs):
        """
        Always keep guests in sync with adults + children
        Prevents NOT NULL errors and data mismatch
        """
        self.guests = (self.adults or 0) + (self.children or 0)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Booking #{self.id} – {self.guest_name}"

class ResortMedia(models.Model):
    MEDIA_TYPE_CHOICES = (
        ("image", "Image"),
        ("video", "Video"),
    )

    resort = models.ForeignKey(
        Resort,
        related_name="media",
        on_delete=models.CASCADE
    )

    file = models.FileField(upload_to="resort_media/")
    media_type = models.CharField(
        max_length=10,
        choices=MEDIA_TYPE_CHOICES,
        default="image"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

class Payment(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE)
    payment_id = models.CharField(max_length=100)
    payment_method = models.CharField(max_length=50)
    payment_time = models.DateTimeField(auto_now_add=True)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    refunded = models.BooleanField(default=False) 
    refund_amount = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    refund_date = models.DateTimeField(blank=True, null=True)
    


    def __str__(self):
        return f"Payment for Booking ID {self.booking.id}"

class Guest(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='guest_list')
    full_name = models.CharField(max_length=100)
    age = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.full_name} (Booking ID: {self.booking.id})"
class Package(models.Model):
    resort = models.ForeignKey(
        "Resort",
        on_delete=models.CASCADE,
        related_name="packages"
    )

    # ================= BASIC INFO =================
    name = models.CharField(max_length=100)

    duration = models.CharField(
        max_length=50,
        help_text="Example: Day Pass, Overnight, Weekend"
    )

    # ================= PRICING =================
    price = models.PositiveIntegerField(
        help_text="Total price for fixed package OR per-adult price for normal package"
    )

    # ================= FIXED GROUP LOGIC =================
    is_fixed_group = models.BooleanField(
        default=False,
        help_text="Enable for Couple / Family / Group packages"
    )

    fixed_adults = models.PositiveIntegerField(
        default=0,
        help_text="Number of adults included (e.g. 2 for Couple)"
    )

    # ================= CHILD LOGIC =================
    child_age_limit = models.PositiveIntegerField(
        default=5,
        help_text="Children up to this age are free"
    )

    allow_child_package = models.BooleanField(
        default=True,
        help_text="Allow adding children above age limit"
    )

    child_price = models.PositiveIntegerField(
        default=0,
        help_text="Price per child above age limit (0 = free)"
    )

    # ================= DETAILS =================
    includes = models.JSONField(
        default=list,
        help_text='Example: ["Breakfast", "Lunch", "Pool Access"]'
    )

    is_popular = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    # ================= VALIDATION =================
    def clean(self):
        """
        Prevent wrong or unsafe configurations
        """

        # Fixed group rules
        if self.is_fixed_group:
            if self.fixed_adults <= 0:
                raise ValidationError(
                    "Fixed group packages must have fixed_adults greater than 0."
                )

            # Recommended safety: fixed packages shouldn't mix child pricing
            if self.allow_child_package and self.child_price > 0:
                raise ValidationError(
                    "Fixed group packages should not have child pricing enabled."
                )

        # Non-fixed packages must not define fixed adults
        if not self.is_fixed_group and self.fixed_adults > 0:
            raise ValidationError(
                "fixed_adults must be 0 for non-fixed packages."
            )

        # Child pricing consistency
        if self.child_price > 0 and not self.allow_child_package:
            raise ValidationError(
                "Child price is set but child package is disabled."
            )

    # ================= DISPLAY =================
    def __str__(self):
        if self.is_fixed_group:
            return f"{self.name} · {self.fixed_adults} Adults · ₹{self.price}"
        return f"{self.name} · ₹{self.price}/Adult"


class Blog(models.Model):
    title = models.CharField(max_length=200)
    excerpt = models.TextField(blank=True, null=True)
    content = models.TextField()
    image = models.ImageField(upload_to='blogs/',null=True)
    date_posted = models.DateField(auto_now_add=True)

    def __str__(self):
        return self.title


class GalleryImage(models.Model):
    title = models.CharField(max_length=100)
    image = models.ImageField(upload_to='gallery/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title
# models.py
class Offer(models.Model):
    title = models.CharField(max_length=255)
    description = models.TextField()
    discount_percent = models.IntegerField()
    valid_until = models.DateTimeField()
    image = models.ImageField(upload_to='offers/', blank=True, null=True)

class Wishlist(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    resort = models.ForeignKey(Resort, on_delete=models.CASCADE)
    added_on = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user} -> {self.resort.name}"
    



class CustomUserManager(BaseUserManager):
    def create_user(self, email, phone, password=None, **extra_fields):
        if not email:
            raise ValueError("Users must have an email address")

        email = self.normalize_email(email)

        user = self.model(
            email=email,
            phone=phone,
            **extra_fields
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, phone, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)

        return self.create_user(email, phone, password, **extra_fields)


class CustomUser(AbstractUser):
    username = None # Removed username
    name = models.CharField(max_length=150, default="User")

    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=15, unique=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['phone']

    objects = CustomUserManager()  # <-- IMPORTANT

    def __str__(self):
        return self.email


class PasswordResetOTP(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    otp = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    is_used = models.BooleanField(default=False)

    def __str__(self):
        return f"OTP for {self.user.username} - {self.otp}"
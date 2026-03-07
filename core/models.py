from django.db import models
from django.contrib.auth.models import User
from datetime import date


class AttendanceRecord(models.Model):
    date = models.DateField()
    vehicle_number = models.CharField(max_length=50)
    shift_type = models.CharField(max_length=50)  # Day / Night
    employee_name = models.CharField(max_length=150)
    employee_id = models.CharField(max_length=50, null=True, blank=True)
    designation = models.CharField(max_length=50)  # PILOT / EMT

    class Meta:
        unique_together = ('date', 'vehicle_number', 'shift_type', 'designation')

    def __str__(self):
        return f"{self.vehicle_number} - {self.date} - {self.employee_name}"


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    mobile = models.CharField(max_length=10, unique=True, null=True, blank=True)
    alternate_mobile = models.CharField(max_length=10, default="0000000000")

    # --- 1. ट्रायल और सस्पेंशन स्टेटस ---
    is_trial_ended = models.BooleanField(default=False)
    is_suspended = models.BooleanField(default=False)  # गंभीर धोखाधड़ी पर ब्लॉक के लिए
    is_recharge_blocked = models.BooleanField(default=False)  # ट्रायल खत्म होने पर

    # --- 2. UTR और पेमेंट ट्रैकिंग (Optimized) ---
    # db_index=True लगाने से डुप्लीकेट UTR सर्च करना बहुत तेज हो जाता है
    utr_number = models.CharField(max_length=12, null=True, blank=True, db_index=True)
    is_utr_submitted = models.BooleanField(default=False)

    PAYMENT_CHOICES = [
        ('Unpaid', 'Unpaid'),
        ('Pending', 'Pending'),
        ('Verified', 'Verified'),
        ('Rejected', 'Rejected')
    ]
    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_CHOICES,
        default='Unpaid'
    )

    # --- 3. सुरक्षा और रिजेक्शन ट्रैकिंग ---
    invalid_utr_attempts = models.IntegerField(default=0)
    last_rejection_reason = models.TextField(null=True, blank=True)

    # --- 4. पुराने/जरूरी डेट फील्ड्स ---
    trial_expiry = models.DateField(default=date.today)
    is_paid = models.BooleanField(default=False)
    paid_until = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"{self.user.username} ({self.mobile if self.mobile else 'No Mobile'})"
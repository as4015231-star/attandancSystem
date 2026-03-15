from django.db import models
from django.contrib.auth.models import User
from datetime import date

# --- 1. अटेंडेंस रिकॉर्ड मॉडल ---
class AttendanceRecord(models.Model):
    date = models.DateField()
    vehicle_number = models.CharField(max_length=50)
    shift_type = models.CharField(max_length=50)
    employee_name = models.CharField(max_length=150)
    employee_id = models.CharField(max_length=50, null=True, blank=True)
    designation = models.CharField(max_length=50)

    class Meta:
        unique_together = ('date', 'vehicle_number', 'shift_type', 'designation')

    def __str__(self):
        return f"{self.vehicle_number} - {self.date} - {self.employee_name}"


# --- 2. यूजर प्रोफाइल मॉडल ---
class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    mobile = models.CharField(max_length=10, unique=True, null=True, blank=True)
    alternate_mobile = models.CharField(max_length=10, default="0000000000")

    is_trial_ended = models.BooleanField(default=False)
    is_suspended = models.BooleanField(default=False)
    is_recharge_blocked = models.BooleanField(default=False)

    utr_number = models.CharField(max_length=12, null=True, blank=True, db_index=True)
    is_utr_submitted = models.BooleanField(default=False)

    PAYMENT_CHOICES = [
        ('Unpaid', 'Unpaid'),
        ('Pending', 'Pending'),
        ('Verified', 'Verified'),
        ('Rejected', 'Rejected')
    ]
    payment_status = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default='Unpaid')

    invalid_utr_attempts = models.IntegerField(default=0)
    last_rejection_reason = models.TextField(null=True, blank=True)

    trial_expiry = models.DateField(default=date.today)
    is_paid = models.BooleanField(default=False)
    paid_until = models.DateField(null=True, blank=True)

    last_login_ip = models.GenericIPAddressField(null=True, blank=True)
    last_city = models.CharField(max_length=100, null=True, blank=True)
    last_device = models.CharField(max_length=255, null=True, blank=True)
    last_browser = models.CharField(max_length=100, null=True, blank=True)

    def __str__(self):
        return f"{self.user.username} ({self.mobile if self.mobile else 'No Mobile'})"


# --- 3. डेली एक्टिविटी मॉडल ---
class DailyActivity(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    date = models.DateField(default=date.today)
    minutes_spent = models.IntegerField(default=0)

    class Meta:
        unique_together = ('user', 'date')

    def __str__(self):
        return f"{self.user.username} - {self.date} - {self.minutes_spent} Min"


# --- 4. एडमिन QR कोड मॉडल ---
class AdminQRCode(models.Model):
    qr_image = models.ImageField(upload_to='admin_qrs/')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"QR Uploaded at {self.uploaded_at}"

# --- 5. यूजर फीडबैक और इंटरनल रिप्लाई मॉडल (अब यह बाहर है) ---
class UserFeedback(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    subject = models.CharField(max_length=200)
    message = models.TextField()

    # एडमिन का जवाब (Internal Reply - No WhatsApp needed)
    admin_reply = models.TextField(null=True, blank=True)

    # ट्रैकिंग फील्ड्स
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        status = "Resolved" if self.is_resolved else "Pending"
        return f"{self.user.username} - {self.subject} ({status})"
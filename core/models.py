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
        # डुप्लीकेट एंट्री रोकने के लिए
        unique_together = ('date', 'vehicle_number', 'shift_type', 'designation')

    def __str__(self):
        return f"{self.vehicle_number} - {self.date} - {self.employee_name}"


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)

    # null=True और blank=True जोड़ने से पुराने यूज़र्स के कारण माइग्रेशन एरर नहीं आएगा
    # unique=True यह सुनिश्चित करेगा कि एक नंबर से एक ही अकाउंट बने
    mobile = models.CharField(max_length=10, unique=True, null=True, blank=True)

    # alternate_mobile में default दिया है, इसलिए इसमें एरर नहीं आएगा
    alternate_mobile = models.CharField(max_length=10, default="0000000000")

    # ट्रायल और पेमेंट की जानकारी
    trial_expiry = models.DateField(default=date.today)
    is_paid = models.BooleanField(default=False)
    paid_until = models.DateField(null=True, blank=True)

    def __str__(self):
        # सुरक्षित चेक: अगर मोबाइल न हो तो केवल यूजरनेम दिखाएं
        return f"{self.user.username} ({self.mobile if self.mobile else 'No Mobile'})"
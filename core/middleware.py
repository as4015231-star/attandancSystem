import datetime
from django.utils import timezone
from django.conf import settings
from .models import UserProfile, DailyActivity
import requests


class UserTrackingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            self.track_user_info(request)
            self.track_time_spent(request)

        response = self.get_response(request)
        return response

    def track_user_info(self, request):
        # 1. IP Address प्राप्त करना
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')

        # 2. डिवाइस और ब्राउज़र की जानकारी (django-user-agents के जरिए)
        device = "PC"
        if request.user_agent.is_mobile:
            device = "Mobile"
        elif request.user_agent.is_tablet:
            device = "Tablet"

        browser = request.user_agent.browser.family
        os = request.user_agent.os.family

        # 3. डेटाबेस अपडेट (UserProfile)
        # नोट: शहर के लिए हम एक फ्री API (ip-api.com) का उपयोग कर सकते हैं
        profile = UserProfile.objects.filter(user=request.user).first()
        if profile:
            profile.last_login_ip = ip
            profile.last_device = f"{device} ({os})"
            profile.last_browser = browser

            # शहर की जानकारी (केवल तभी जब IP बदला हो, ताकि API पर लोड न पड़े)
            if not profile.last_city or profile.last_login_ip != ip:
                try:
                    response = requests.get(f'http://ip-api.com/json/{ip}?fields=city', timeout=5)
                    profile.last_city = response.json().get('city', 'Unknown')
                except:
                    profile.last_city = "Unknown"

            profile.save()

    def track_time_spent(self, request):
        today = timezone.now().date()
        activity, created = DailyActivity.objects.get_or_create(user=request.user, date=today)

        # सेशन में आखिरी एक्टिविटी चेक करें
        last_activity = request.session.get('last_activity')
        now = int(timezone.now().timestamp())

        if last_activity:
            duration = now - last_activity
            # अगर यूजर 30 मिनट (1800 sec) से ज्यादा शांत है, तो उसे सेशन एंड मानें
            if duration < 1800:
                # सेकंड्स को मिनट में बदलकर जोड़ें
                activity.minutes_spent += max(1, duration // 60)
                activity.save()

        request.session['last_activity'] = now
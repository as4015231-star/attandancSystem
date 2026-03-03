import pandas as pd
import os
import pytz
from datetime import timedelta, datetime

from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.utils import timezone
from django.contrib.auth.decorators import login_required, user_passes_test

from .models import AttendanceRecord, UserProfile

# --- Automation Import Handling (UPDATED) ---
# चूँकि आपने automation.py को core फोल्डर में मूव कर दिया है,
# अब यह सिम्पल इम्पोर्ट काम करेगा:
from .automation import run_automation


# --- 1. ऑथेंटिकेशन (Login/Logout/Signup) ---

def login_view(request):
    if request.user.is_authenticated:
        return redirect('search')
    if request.method == "POST":
        mobile = request.POST.get('mobile', '').strip()
        password = request.POST.get('password', '').strip()
        user = authenticate(request, username=mobile, password=password)
        if user is not None:
            login(request, user)
            return redirect('search')
        messages.error(request, "गलत मोबाइल नंबर या पासवर्ड।")
    return render(request, 'login.html')


def logout_view(request):
    logout(request)
    return redirect('login')


def signup_view(request):
    if request.user.is_authenticated: return redirect('search')
    if request.method == "POST":
        mobile = request.POST.get('mobile', '').strip()
        alt_mobile = request.POST.get('alternate_mobile', '').strip()
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')

        if password != confirm_password:
            messages.error(request, "पासवर्ड मैच नहीं हुए।")
            return render(request, 'signup.html')

        if User.objects.filter(username=mobile).exists():
            messages.error(request, "यह मोबाइल नंबर पहले से रजिस्टर्ड है।")
            return render(request, 'signup.html')

        user = User.objects.create_user(username=mobile, password=password)
        UserProfile.objects.create(user=user, mobile=mobile, alternate_mobile=alt_mobile)
        messages.success(request, "रजिस्ट्रेशन सफल!")
        return redirect('login')
    return render(request, 'signup.html')


def password_reset_change(request):
    if request.method == "POST":
        mobile = request.POST.get('mobile', '').strip()
        alt_num = request.POST.get('alternate_mobile', '').strip()
        new_pass = request.POST.get('new_password')
        try:
            user = User.objects.get(username=mobile)
            profile = UserProfile.objects.get(user=user)
            if profile.alternate_mobile == alt_num:
                user.set_password(new_pass)
                user.save()
                messages.success(request, "पासवर्ड बदल गया!")
                return redirect('login')
            messages.error(request, "गलत रिकवरी नंबर।")
        except:
            messages.error(request, "यूजर नहीं मिला।")
    return render(request, 'password_reset_change.html')


# --- 2. मुख्य सर्च और डबल शिफ्ट रिपोर्ट ---

@login_required(login_url='login')
def search_attendance(request):
    last_updated = ""
    file_path = 'processed_data.csv'
    if os.path.exists(file_path):
        mtime = os.path.getmtime(file_path)
        last_updated = datetime.fromtimestamp(mtime).strftime('%d-%m-%Y %I:%M %p')

    IST = pytz.timezone('Asia/Kolkata')
    now = timezone.now().astimezone(IST)
    current_hour = now.hour
    today_date = now.date()
    yesterday_date = today_date - timedelta(days=1)

    double_shift_employees = []
    shift_title = ""

    # 9 AM Logic
    if current_hour >= 21 or current_hour < 9:
        target_date = yesterday_date if current_hour < 9 else today_date
        day_ids = AttendanceRecord.objects.filter(date=target_date, shift_type__iexact='Day').values_list('employee_id',
                                                                                                          flat=True)
        double_shift_employees = AttendanceRecord.objects.filter(date=target_date, shift_type__iexact='Night',
                                                                 employee_id__in=day_ids).values('employee_name',
                                                                                                 'employee_id',
                                                                                                 'designation').distinct().order_by(
            'designation')
        shift_title = f"आज दिन + आज रात ({target_date})"
    else:
        day_ids = AttendanceRecord.objects.filter(date=today_date, shift_type__iexact='Day').values_list('employee_id',
                                                                                                         flat=True)
        double_shift_employees = AttendanceRecord.objects.filter(date=yesterday_date, shift_type__iexact='Night',
                                                                 employee_id__in=day_ids).values('employee_name',
                                                                                                 'employee_id',
                                                                                                 'designation').distinct().order_by(
            'designation')
        shift_title = f"कल रात ({yesterday_date}) + आज दिन ({today_date})"

    show_button = True if double_shift_employees.exists() else False

    pivot_data = {}
    unique_dates = []
    search_type = None
    query_val = ""

    if request.method == "POST":
        v_num = request.POST.get('vehicle_num', '').strip().upper()
        g_id = request.POST.get('gid', '').strip()

        if v_num:
            search_type = 'vehicle'
            query_val = v_num
            records = AttendanceRecord.objects.filter(vehicle_number__icontains=v_num).order_by('date')
            if records.exists():
                unique_dates = sorted(list(set(records.values_list('date', flat=True))))
                for role in ['PILOT', 'EMT']:
                    pivot_data[role] = {'Day': {}, 'Night': {}}
                    for d in unique_dates:
                        d_rec = records.filter(date=d, designation__icontains=role, shift_type__iexact='Day').first()
                        n_rec = records.filter(date=d, designation__icontains=role, shift_type__iexact='Night').first()
                        pivot_data[role]['Day'][d] = f"{d_rec.employee_name}-{d_rec.employee_id}" if d_rec else ""
                        pivot_data[role]['Night'][d] = f"{n_rec.employee_name}-{n_rec.employee_id}" if n_rec else ""
            else:
                messages.error(request, f"गाड़ी नंबर '{v_num}' का कोई रिकॉर्ड नहीं मिला।")

        elif g_id:
            search_type = 'employee'
            query_val = g_id
            records = AttendanceRecord.objects.filter(employee_id__iexact=g_id).order_by('date')
            if records.exists():
                unique_dates = sorted(list(set(records.values_list('date', flat=True))))
                display_name = f"{records.first().employee_name} ({g_id})"
                pivot_data[display_name] = {'Day': {}, 'Night': {}}
                for d in unique_dates:
                    d_rec = records.filter(date=d, shift_type__iexact='Day').first()
                    n_rec = records.filter(date=d, shift_type__iexact='Night').first()
                    pivot_data[display_name]['Day'][
                        d] = f"{d_rec.vehicle_number} ({d_rec.designation})" if d_rec else ""
                    pivot_data[display_name]['Night'][
                        d] = f"{n_rec.vehicle_number} ({n_rec.designation})" if n_rec else ""
            else:
                messages.error(request, f"कर्मचारी GID '{g_id}' का कोई रिकॉर्ड नहीं मिला।")

    return render(request, 'search.html', {
        'pivot_data': pivot_data,
        'unique_dates': unique_dates,
        'search_type': search_type,
        'query_val': query_val,
        'double_shift_employees': double_shift_employees,
        'show_button': show_button,
        'shift_title': shift_title,
        'last_updated_time': last_updated
    })


# --- 3. एडमिन फंक्शन (Dashboard/Upload/Sync/Reset) ---

# @user_passes_test(lambda u: u.is_staff, login_url='search')
# def admin_dashboard(request):
#     """ मुख्य एडमिन डैशबोर्ड पेज लोड करने के लिए """
#     return render(request, 'admin_dashboard.html', {
#         'total_records': AttendanceRecord.objects.count(),
#         'all_profiles': UserProfile.objects.all()
#     })
@user_passes_test(lambda u: u.is_staff, login_url='search')
def admin_dashboard(request):
    """ मुख्य एडमिन डैशबोर्ड - यहाँ हम Last Updated Time भी भेज रहे हैं """

    last_updated = "डेटा उपलब्ध नहीं"
    file_path = os.path.join(os.getcwd(), 'processed_data.csv')  # फाइल का पाथ

    if os.path.exists(file_path):
        # फाइल के आखिरी बार मॉडिफाई होने का समय निकालें
        mtime = os.path.getmtime(file_path)
        last_updated = datetime.fromtimestamp(mtime).strftime('%d-%m-%Y %I:%M %p')

    return render(request, 'admin_dashboard.html', {
        'total_records': AttendanceRecord.objects.count(),
        'all_profiles': UserProfile.objects.all(),
        'last_updated': last_updated  # यह हम टेम्पलेट को भेज रहे हैं
    })


@user_passes_test(lambda u: u.is_staff, login_url='search')
def manual_csv_upload(request):
    """ मैन्युअल फाइल अपलोड बटन का लॉजिक """
    if request.method == "POST" and request.FILES.get('csv_file'):
        file = request.FILES['csv_file']
        try:
            df = pd.read_csv(file, encoding='latin-1')
            df.to_csv('processed_data.csv', index=False)
            df.columns = [str(c).strip().lower() for c in df.columns]

            # डेटा रिप्लेस करने के लिए पुराना डिलीट करें
            AttendanceRecord.objects.all().delete()

            success_count = 0
            for _, row in df.iterrows():
                try:
                    emp_id = str(row.get('employee_id', '')).split('.')[0].strip()
                    v_val = str(row.get('vehicle_number', '')).strip().upper()
                    if v_val.endswith('.0'): v_val = v_val[:-2]

                    d_val = str(row.get('date', '')).strip()
                    clean_date = pd.to_datetime(d_val, dayfirst=True, errors='coerce').date()

                    if pd.isnull(clean_date) or not emp_id:
                        clean_date = timezone.now().date()  # Safety fallback

                    AttendanceRecord.objects.create(
                        date=clean_date,
                        employee_id=emp_id,
                        shift_type=str(row.get('shift_type', 'Day')).strip().capitalize(),
                        vehicle_number=v_val,
                        designation=str(row.get('designation', 'PILOT')).strip().upper(),
                        employee_name=str(row.get('employee_name', 'Unknown')).strip(),
                    )
                    success_count += 1
                except:
                    continue
            messages.success(request, f"सफलता! {success_count} रिकॉर्ड मैन्युअल रूप से अपलोड हुए।")
        except Exception as e:
            messages.error(request, f"सिस्टम एरर: {str(e)}")
    return redirect('admin_dashboard')


@user_passes_test(lambda u: u.is_staff, login_url='search')
def sync_and_clean_data(request):
    """ 'ऑटो-सिंक' बटन जो automation.py को ट्रिगर करता है """
    if request.method == "POST":
        try:
            # 1. डेटाबेस साफ करें
            AttendanceRecord.objects.all().delete()
            # 2. ऑटोमेशन फाइल चलायें
            run_automation()
            messages.success(request, "ऑटोमेशन सफल! डेटा सिंक हो गया है।")
        except Exception as e:
            messages.error(request, f"ऑटोमेशन विफल: {str(e)}")
    return redirect('admin_dashboard')


@user_passes_test(lambda u: u.is_staff, login_url='search')
def reset_attendance_data(request):
    """ सिर्फ डेटा डिलीट करने के लिए """
    if request.method == "POST":
        AttendanceRecord.objects.all().delete()
        messages.success(request, "डेटाबेस पूरी तरह खाली कर दिया गया है।")
    return redirect('admin_dashboard')


def submit_utr(request):
    """ पेमेंट/UTR सबमिशन के लिए सुरक्षित रीडायरेक्ट """
    return redirect('admin_dashboard')
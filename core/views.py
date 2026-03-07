import pandas as pd
import os
import pytz
from datetime import timedelta, datetime

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.utils import timezone
from django.contrib.auth.decorators import login_required, user_passes_test

from .models import AttendanceRecord, UserProfile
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


# --- 2. मुख्य सर्च (With Payment/Block Checks) ---

@login_required(login_url='login')
def search_attendance(request):
    profile = request.user.userprofile

    # सुरक्षा चेक (ACC_SUSPENDED)
    if profile.is_suspended:
        return render(request, 'blocked.html', {'reason': 'security'})

    # रिचार्ज चेक (सेवाएं अस्थायी रूप से बंद)
    # सुधार: अगर स्टेटस Pending है, तो ब्लॉक पेज न दिखाएं
    if profile.is_recharge_blocked and profile.payment_status != 'Pending':
        return render(request, 'blocked.html', {'reason': 'no_recharge'})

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

    # Double Shift Logic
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
        'pivot_data': pivot_data, 'unique_dates': unique_dates,
        'search_type': search_type, 'query_val': query_val,
        'double_shift_employees': double_shift_employees,
        'show_button': show_button, 'shift_title': shift_title,
        'last_updated_time': last_updated
    })


# --- 3. यूजर के लिए पेमेंट पेज (Fix for Block Loop) ---

from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.contrib import messages


# --- नया फंक्शन: लाइव डुप्लीकेट चेक करने के लिए (AJAX) ---
def check_utr_exists(request):
    utr = request.GET.get('utr', None)
    # यह चेक करेगा कि क्या यह UTR किसी भी प्रोफाइल में पहले से मौजूद है
    exists = UserProfile.objects.filter(utr_number=utr).exists()
    return JsonResponse({'exists': exists})


@login_required
def payment_page(request):
    profile = request.user.userprofile

    if request.method == 'POST':
        utr = request.POST.get('utr_number').strip()

        # 1. दोबारा सुरक्षा जांच: क्या यह UTR पहले से इस्तेमाल हुआ है?
        # (इसे 'exclude' किया ताकि यूजर अपना ही पुराना नंबर अपडेट कर सके अगर पेंडिंग हो)
        is_duplicate = UserProfile.objects.filter(utr_number=utr).exclude(user=request.user).exists()

        if is_duplicate:
            messages.error(request, "यह UTR नंबर पहले से इस्तेमाल किया जा चुका है। कृपया सही नंबर डालें।")
            return redirect('payment_page')

        # 2. डेटा अपडेट: ब्लॉक हटाना और स्टेटस बदलना
        profile.utr_number = utr
        profile.payment_status = 'Pending'
        profile.is_recharge_blocked = False  # ब्लॉक की दीवार हट गई
        profile.is_utr_submitted = True
        profile.is_trial_ended = True
        profile.save()

        profile.refresh_from_db()
        # सफलता का संदेश (Optional)
        messages.success(request, "आपका UTR सफलतापूर्वक सबमिट हो गया है। वेरिफिकेशन में 30 मिनट लग सकते हैं।")

        return redirect('search')  # अब यह सीधे सर्च पेज पर नीला बैनर दिखाएगा

    return render(request, 'payment.html', {'profile': profile})

# --- 4. एडमिन यूजर मैनेजमेंट और टॉगल कंट्रोल ---

@user_passes_test(lambda u: u.is_staff)
def user_management(request):
    profiles = UserProfile.objects.all().order_by('-id')
    return render(request, 'user_management.html', {'profiles': profiles})


@user_passes_test(lambda u: u.is_staff)
def toggle_user_status(request, profile_id, action):
    profile = get_object_or_404(UserProfile, id=profile_id)
    if action == 'end_trial':
        profile.is_trial_ended = True
    elif action == 'block_recharge':
        profile.is_recharge_blocked = True
        profile.payment_status = 'Blocked'  # स्टेटस भी बदलें
    elif action == 'suspend':
        profile.is_suspended = True
    elif action == 'activate':
        profile.is_suspended = False
        profile.is_recharge_blocked = False
        profile.is_trial_ended = False
        profile.is_utr_submitted = False
        profile.payment_status = 'Verified'
        profile.utr_number = None
    elif action == 'reject_utr':
        profile.payment_status = 'Rejected'
        profile.is_utr_submitted = False
        profile.is_recharge_blocked = True  # दोबारा ब्लॉक करें
        profile.invalid_utr_attempts += 1
    profile.save()
    return redirect('user_management')


# --- 5. एक्सेल से ऑटो-वेरिफिकेशन ---

@user_passes_test(lambda u: u.is_staff)
def bulk_verify_utr(request):
    if request.method == "POST" and request.FILES.get('bank_excel'):
        file = request.FILES['bank_excel']
        try:
            df = pd.read_excel(file)
            verified_count = 0
            pending_profiles = UserProfile.objects.filter(payment_status='Pending', utr_number__isnull=False)

            for profile in pending_profiles:
                match = df[df['UTR'].astype(str) == str(profile.utr_number)]
                if not match.empty:
                    amount = match.iloc[0]['Amount']
                    if amount >= 10:  # ₹10 या उससे ज्यादा
                        profile.payment_status = 'Verified'
                        profile.is_recharge_blocked = False
                        profile.is_trial_ended = False
                        profile.is_utr_submitted = False
                        profile.save()
                        verified_count += 1

            messages.success(request, f"सफलता! {verified_count} यूजर्स ऑटो-वेरिफाई होकर एक्टिव हो गए।")
        except Exception as e:
            messages.error(request, f"एक्सेल प्रोसेसिंग एरर: {str(e)}")
    return redirect('user_management')


# --- 6. एडमिन डैशबोर्ड और डेटा ऑपरेशन्स ---

@user_passes_test(lambda u: u.is_staff)
def admin_dashboard(request):
    last_updated = "डेटा उपलब्ध नहीं"
    file_path = 'processed_data.csv'
    if os.path.exists(file_path):
        mtime = os.path.getmtime(file_path)
        last_updated = datetime.fromtimestamp(mtime).strftime('%d-%m-%Y %I:%M %p')

    return render(request, 'admin_dashboard.html', {
        'total_records': AttendanceRecord.objects.count(),
        'all_profiles': UserProfile.objects.all(),
        'last_updated': last_updated
    })


@user_passes_test(lambda u: u.is_staff)
def manual_csv_upload(request):
    if request.method == "POST" and request.FILES.get('csv_file'):
        file = request.FILES['csv_file']
        try:
            df = pd.read_csv(file, encoding='latin-1')
            df.to_csv('processed_data.csv', index=False)
            AttendanceRecord.objects.all().delete()
            success_count = 0
            for _, row in df.iterrows():
                try:
                    emp_id = str(row.iloc[11]).split('.')[0].strip()
                    AttendanceRecord.objects.create(
                        date=pd.to_datetime(row.iloc[0], dayfirst=True, errors='coerce').date(),
                        employee_id=emp_id,
                        shift_type=str(row.iloc[16]).strip().capitalize(),
                        vehicle_number=str(row.iloc[19]).replace('.0', '').strip(),
                        designation=str(row.iloc[1]).strip().upper(),
                        employee_name=str(row.iloc[8]).strip(),
                    )
                    success_count += 1
                except:
                    continue
            messages.success(request, f"सफलता! {success_count} रिकॉर्ड अपलोड हुए।")
        except Exception as e:
            messages.error(request, f"सिस्टम एरर: {str(e)}")
    return redirect('admin_dashboard')


@user_passes_test(lambda u: u.is_staff)
def sync_and_clean_data(request):
    if request.method == "POST":
        try:
            AttendanceRecord.objects.all().delete()
            run_automation()
            messages.success(request, "ऑटोमेशन सफल! डेटा सिंक हो गया है।")
        except Exception as e:
            messages.error(request, f"ऑटोमेशन विफल: {str(e)}")
    return redirect('admin_dashboard')


@user_passes_test(lambda u: u.is_staff)
def reset_attendance_data(request):
    if request.method == "POST":
        AttendanceRecord.objects.all().delete()
        messages.success(request, "डेटाबेस पूरी तरह खाली कर दिया गया है।")
    return redirect('admin_dashboard')
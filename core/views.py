import pandas as pd
import os
import pytz
import csv
import datetime
from datetime import timedelta, date

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.utils import timezone
from django.contrib.auth.decorators import login_required, user_passes_test
from django.http import HttpResponse, JsonResponse

# सभी मॉडल्स एक साथ (UserFeedback यहाँ जोड़ दिया गया है)
from .models import AttendanceRecord, UserProfile, AdminQRCode, DailyActivity, UserFeedback
from .automation import run_automation
from django.core.paginator import Paginator
from django.db.models import Q # अगर सर्च के लिए Q इम्पोर्ट नहीं है तो ऊपर जोड़ें




# --- 1. ऑथेंटिकेशन (Login/Logout/Signup) ---
def login_view(request):
    if request.user.is_authenticated: return redirect('search')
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
    # आज की तारीख (IST के अनुसार)
    IST = pytz.timezone('Asia/Kolkata')
    today_date = timezone.now().astimezone(IST).date()

    # --- 1. सुरक्षा और एक्सपायरी चेक (Security & Expiry Checks) ---

    # सस्पेंड चेक
    if profile.is_suspended:
        return render(request, 'blocked.html', {'reason': 'security'})

    # ऑटो-एक्सपायरी लॉजिक: अगर 'Verified' है पर तारीख निकल चुकी है
    if profile.payment_status == 'Verified' and profile.paid_until and profile.paid_until < today_date:
        profile.is_recharge_blocked = True
        profile.payment_status = 'Unpaid'  # स्टेटस वापस बदलें
        profile.is_paid = False
        profile.save()
        return render(request, 'blocked.html', {'reason': 'no_recharge'})

    # ट्रायल और ब्लॉक चेक
    if (profile.is_trial_ended or profile.is_recharge_blocked) and profile.payment_status != 'Pending':
        if profile.payment_status != 'Verified':
            return render(request, 'blocked.html', {'reason': 'no_recharge'})

    # --- 2. डेटा अपडेट समय (Last Updated) ---
    last_updated = ""
    file_path = 'processed_data.csv'
    if os.path.exists(file_path):
        mtime = os.path.getmtime(file_path)
        last_updated = datetime.datetime.fromtimestamp(mtime).strftime('%d-%m-%Y %I:%M %p')

    # --- 3. शिफ्ट लॉजिक (Shift Logic) ---
    now = timezone.now().astimezone(IST)
    current_hour = now.hour
    yesterday_date = today_date - timedelta(days=1)

    double_shift_employees, shift_title = [], ""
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
    pivot_data, unique_dates, search_type, query_val = {}, [], None, ""

    # --- 4. सर्च हैंडलिंग (Search Handling) ---
    if request.method == "POST":
        v_num = request.POST.get('vehicle_num', '').strip().upper()
        g_id = request.POST.get('gid', '').strip()

        if v_num:
            search_type, query_val = 'vehicle', v_num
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
            search_type, query_val = 'employee', g_id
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

# --- 3. यूजर पेमेंट और UTR चेक ---
def check_utr_exists(request):
    utr = request.GET.get('utr', None)
    exists = UserProfile.objects.filter(utr_number=utr).exists()
    return JsonResponse({'exists': exists})

@login_required
def payment_page(request):
    profile = request.user.userprofile
    if request.method == 'POST':
        utr = request.POST.get('utr_number').strip()
        if UserProfile.objects.filter(utr_number=utr).exclude(user=request.user).exists():
            messages.error(request, "यह UTR नंबर पहले से इस्तेमाल किया जा चुका है।")
            return redirect('payment_page')
        profile.utr_number, profile.payment_status = utr, 'Pending'
        profile.is_recharge_blocked, profile.is_utr_submitted = False, True
        profile.is_trial_ended = True
        profile.save()
        messages.success(request, "UTR सबमिट हो गया है।")
        return redirect('search')
    latest_qr = AdminQRCode.objects.filter(is_active=True).last()
    return render(request, 'payment.html', {'profile': profile, 'latest_qr': latest_qr})

# --- 4. एडमिन यूजर मैनेजमेंट (With Red Badge Logic) ---



@user_passes_test(lambda u: u.is_staff)
def user_management(request):
    # 1. सर्च हैंडलिंग (नाम या UTR से ढूंढने के लिए)
    query = request.GET.get('search', '')
    if query:
        # सर्च होने पर फिल्टर करें
        user_list = UserProfile.objects.filter(
            Q(user__username__icontains=query) | Q(utr_number__icontains=query)
        ).order_by('-id')
    else:
        # वरना सभी दिखाएँ
        user_list = UserProfile.objects.all().order_by('-id')

    # 2. पेंगिनेशन सेटअप: एक पेज पर 20 यूजर्स
    paginator = Paginator(user_list, 20)
    page_number = request.GET.get('page')
    profiles = paginator.get_page(page_number) # इसे ही HTML में भेज रहे हैं

    # 3. डेटा को रेंडर करें
    return render(request, 'user_management.html', {
        'profiles': profiles,  # यही नाम HTML के पेंगिनेशन कोड में इस्तेमाल होगा
        'search_query': query
    })

@user_passes_test(lambda u: u.is_staff)
def toggle_user_status(request, profile_id, action):
    profile = get_object_or_404(UserProfile, id=profile_id)
    if action == 'end_trial': profile.is_trial_ended = True
    elif action == 'block_recharge':
        profile.is_recharge_blocked, profile.payment_status = True, 'Blocked'
    elif action == 'suspend': profile.is_suspended = True
    elif action == 'activate':
        profile.is_suspended, profile.is_recharge_blocked = False, False
        profile.is_trial_ended, profile.is_utr_submitted = False, False
        profile.payment_status = 'Verified'
        profile.utr_number = None
        # यहाँ 15 दिन वाला लॉजिक जोड़ें
        profile.paid_until = timezone.now().date() + timedelta(days=15)
        profile.is_paid = True
    elif action == 'reject_utr':
        profile.payment_status, profile.is_utr_submitted = 'Rejected', False
        profile.is_recharge_blocked, profile.invalid_utr_attempts = True, profile.invalid_utr_attempts + 1
    profile.save()
    return redirect('user_management')

# --- 5. एक्सेल और डेटा ऑपरेशन्स ---
@user_passes_test(lambda u: u.is_staff)
def bulk_verify_utr(request):
    if request.method == "POST" and request.FILES.get('bank_excel'):
        file = request.FILES['bank_excel']
        try:
            df = pd.read_excel(file)
            verified_count = 0
            pending_profiles = UserProfile.objects.filter(payment_status='Pending')
            for profile in pending_profiles:
                match = df[df['UTR'].astype(str) == str(profile.utr_number)]
                if not match.empty and match.iloc[0]['Amount'] >= 10:
                    profile.payment_status = 'Verified'
                    profile.is_recharge_blocked = False
                    profile.is_trial_ended = False
                    profile.is_utr_submitted = False
                    # यहाँ 15 दिन वाला लॉजिक जोड़ें
                    profile.paid_until = timezone.now().date() + timedelta(days=15)
                    profile.is_paid = True
                    profile.save()
                    verified_count += 1
            messages.success(request, f"{verified_count} यूजर्स एक्टिव हुए।")
        except Exception as e: messages.error(request, f"एरर: {str(e)}")
    return redirect('user_management')

@user_passes_test(lambda u: u.is_staff)
def admin_dashboard(request):
    last_updated = "डेटा उपलब्ध नहीं"
    if os.path.exists('processed_data.csv'):
        last_updated = datetime.datetime.fromtimestamp(os.path.getmtime('processed_data.csv')).strftime('%d-%m-%Y %I:%M %p')
    return render(request, 'admin_dashboard.html', {'total_records': AttendanceRecord.objects.count(), 'all_profiles': UserProfile.objects.all(), 'last_updated': last_updated})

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
                    AttendanceRecord.objects.create(
                        date=pd.to_datetime(row.iloc[0], dayfirst=True, errors='coerce').date(),
                        employee_id=str(row.iloc[11]).split('.')[0].strip(),
                        shift_type=str(row.iloc[16]).strip().capitalize(),
                        vehicle_number=str(row.iloc[19]).replace('.0', '').strip(),
                        designation=str(row.iloc[1]).strip().upper(),
                        employee_name=str(row.iloc[8]).strip(),
                    )
                    success_count += 1
                except: continue
            messages.success(request, f"{success_count} रिकॉर्ड अपलोड हुए।")
        except Exception as e: messages.error(request, f"एरर: {str(e)}")
    return redirect('admin_dashboard')

@user_passes_test(lambda u: u.is_staff)
def sync_and_clean_data(request):
    if request.method == "POST":
        try:
            AttendanceRecord.objects.all().delete()
            run_automation()
            messages.success(request, "सिंक सफल!")
        except Exception as e: messages.error(request, f"विफल: {str(e)}")
    return redirect('admin_dashboard')

@user_passes_test(lambda u: u.is_staff)
def reset_attendance_data(request):
    if request.method == "POST":
        AttendanceRecord.objects.all().delete()
        messages.success(request, "डेटाबेस खाली कर दिया गया।")
    return redirect('admin_dashboard')

# --- 6. एनालिटिक्स और एक्सपोर्ट ---
@user_passes_test(lambda u: u.is_staff)
def user_analytics_report(request):
    start_date_str, end_date_str = request.GET.get('start_date'), request.GET.get('end_date')
    today = date.today()
    if start_date_str and end_date_str:
        start_date = datetime.datetime.strptime(start_date_str, '%Y-%m-%d').date()
        end_date = datetime.datetime.strptime(end_date_str, '%Y-%m-%d').date()
    else: start_date, end_date = today - timedelta(days=6), today
    date_list, curr_date = [], start_date
    while curr_date <= end_date:
        date_list.append(curr_date)
        curr_date += timedelta(days=1)
    users_data = []
    for profile in UserProfile.objects.all().select_related('user'):
        activities = DailyActivity.objects.filter(user=profile.user, date__range=[start_date, end_date]).values('date', 'minutes_spent')
        act_dict = {a['date']: a['minutes_spent'] for a in activities}
        row_data = [act_dict.get(d, 0) for d in date_list]
        users_data.append({'profile': profile, 'daily_times': row_data, 'total_time': sum(row_data)})
    return render(request, 'admin/analytics.html', {'users_data': users_data, 'date_list': date_list, 'start_date': start_date, 'end_date': end_date})

@user_passes_test(lambda u: u.is_staff)
def export_analytics_csv(request):
    start_date = request.GET.get('start_date', date.today() - timedelta(days=6))
    end_date = request.GET.get('end_date', date.today())
    if isinstance(start_date, str):
        start_date = datetime.datetime.strptime(start_date, '%Y-%m-%d').date()
        end_date = datetime.datetime.strptime(end_date, '%Y-%m-%d').date()
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="Activity_Report_{start_date}.csv"'
    writer = csv.writer(response)
    header = ['Mobile', 'City', 'Device', 'Status', 'UTR Number']
    date_list, curr_date = [], start_date
    while curr_date <= end_date:
        header.append(curr_date.strftime('%d-%m-%Y'))
        date_list.append(curr_date); curr_date += timedelta(days=1)
    header.append('Total Minutes'); writer.writerow(header)
    for profile in UserProfile.objects.all().select_related('user'):
        activities = DailyActivity.objects.filter(user=profile.user, date__range=[start_date, end_date])
        act_dict = {a.date: a.minutes_spent for a in activities}
        row = [profile.mobile, profile.last_city or "Unknown", profile.last_device or "None", profile.payment_status or "Unpaid", f"'{profile.utr_number}" if profile.utr_number else "-"]
        row.extend([act_dict.get(d, 0) for d in date_list])
        row.append(sum([act_dict.get(d, 0) for d in date_list]))
        writer.writerow(row)
    return response

# --- 7. QR और फीडबैक (New/Updated) ---
@user_passes_test(lambda u: u.is_staff)
def manage_qr_page(request):
    if request.method == "POST" and request.FILES.get('qr_code'):
        AdminQRCode.objects.all().update(is_active=False)
        AdminQRCode.objects.create(qr_image=request.FILES['qr_code'], is_active=True)
        return redirect('manage_qr')
    current_qr = AdminQRCode.objects.filter(is_active=True).last()
    return render(request, 'admin/manage_qr.html', {'current_qr': current_qr})

@login_required
def feedback_view(request):
    if request.method == "POST":
        subject, message = request.POST.get('subject'), request.POST.get('message')
        UserFeedback.objects.create(user=request.user, subject=subject, message=message)
        messages.success(request, "संदेश भेज दिया गया है।")
        return redirect('search')
    user_feedbacks = UserFeedback.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'feedback.html', {'user_feedbacks': user_feedbacks})


from django.core.paginator import Paginator  # ऊपर यह इम्पोर्ट जोड़ें


@user_passes_test(lambda u: u.is_staff)
def admin_feedback_inbox(request):
    if request.method == "POST":
        # ... (आपका पुराना POST लॉजिक यहाँ रहेगा, उसे न बदलें)
        feedback_id = request.POST.get('feedback_id')
        reply_text = request.POST.get('admin_reply')
        fb = get_object_or_404(UserFeedback, id=feedback_id)
        fb.admin_reply, fb.is_resolved = reply_text, True
        fb.resolved_at = timezone.now()
        fb.save()
        messages.success(request, "जवाब भेज दिया गया है।")
        return redirect('admin_feedback_inbox')

    # 1. सभी फीडबैक निकालें
    feedback_list = UserFeedback.objects.all().order_by('-created_at')

    # 2. पेंगिनेशन सेटअप (एक पेज पर 10 मैसेज)
    paginator = Paginator(feedback_list, 10)
    page_number = request.GET.get('page')
    feedbacks = paginator.get_page(page_number)  # यह सिर्फ उस पेज के मैसेज लाएगा

    return render(request, 'admin_feedback.html', {'feedbacks': feedbacks})



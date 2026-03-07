from django.contrib import admin
from django.urls import path
from core import views

urlpatterns = [
    # एडमिन पैनल
    path('admin/', admin.site.urls),

    # मुख्य सर्च और अटेंडेंस (Home Page)
    path('', views.search_attendance, name='search'),

    # ऑथेंटिकेशन (Login/Logout/Signup)
    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # पासवर्ड रिसेट
    path('change-password/', views.password_reset_change, name='password_reset'),

    # --- यूजर पेमेंट और ब्लॉक पेज ---
    path('payment/', views.payment_page, name='payment_page'),

    # --- एडमिन कंट्रोल सेंटर (नया पेज) ---
    path('manage-users/', views.user_management, name='user_management'),

    # बटनों के लिए डायनामिक पाथ (Action: end_trial, block_recharge, suspend, activate, reject_utr)
    path('toggle-status/<int:profile_id>/<str:action>/', views.toggle_user_status, name='toggle_user_status'),

    # बैंक एक्सेल से ऑटो-वेरिफिकेशन
    path('bulk-verify/', views.bulk_verify_utr, name='bulk_verify_utr'),

    # --- पुराने एडमिन डैशबोर्ड और डेटा फंक्शन्स ---
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('sync-data/', views.sync_and_clean_data, name='sync_and_clean_data'),
    path('manual-upload/', views.manual_csv_upload, name='manual_csv_upload'),
    path('reset-data/', views.reset_attendance_data, name='reset_attendance_data'),
    path('check-utr/', views.check_utr_exists, name='check_utr_exists'),
]
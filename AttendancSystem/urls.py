from django.contrib import admin
from django.urls import path, re_path  # re_path को जोड़ा गया है
from core import views
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve  # ऑनलाइन फाइल्स सर्व करने के लिए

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

    # --- एडमिन कंट्रोल सेंटर ---
    path('manage-users/', views.user_management, name='user_management'),

    # बटनों के लिए डायनामिक पाथ
    path('toggle-status/<int:profile_id>/<str:action>/', views.toggle_user_status, name='toggle_user_status'),

    # मैन्युअल पेमेंट अप्रूवल (15 दिन के लिए)
    path('approve-payment/<int:profile_id>/', views.approve_single_payment, name='approve_single_payment'),

    # बैंक एक्सेल से ऑटो-वेरिफिकेशन
    path('bulk-verify/', views.bulk_verify_utr, name='bulk_verify_utr'),

    # --- पुराने एडमिन डैशबोर्ड और डेटा फंक्शन्स ---
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('sync-data/', views.sync_and_clean_data, name='sync_and_clean_data'),
    path('manual-upload/', views.manual_csv_upload, name='manual_csv_upload'),
    path('reset-data/', views.reset_attendance_data, name='reset_attendance_data'),
    path('check-utr/', views.check_utr_exists, name='check_utr_exists'),
    path('analytics/', views.user_analytics_report, name='analytics'),
    path('analytics/export/', views.export_analytics_csv, name='export_analytics'),
    path('manage-qr/', views.manage_qr_page, name='manage_qr'),

    # --- NEW: फीडबैक और सपोर्ट सिस्टम ---
    path('feedback/', views.feedback_view, name='user_feedback'),
    path('admin-inbox/', views.admin_feedback_inbox, name='admin_feedback_inbox'),
]

# --- ऑनलाइन सर्वर (DEBUG=False) के लिए स्टेटिक और मीडिया सपोर्ट ---
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
else:
    # यह हिस्सा ऑनलाइन सर्वर पर फोटो और CSS दिखाएगा
    urlpatterns += [
        re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
        re_path(r'^static/(?P<path>.*)$', serve, {'document_root': settings.STATIC_ROOT}),
    ]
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

    # पासवर्ड रिसेट (Security Check आधारित)
    path('change-password/', views.password_reset_change, name='password_reset'),

    # एडमिन डैशबोर्ड (Main View)
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),

    # --- नए पाथ्स जो बटनों के लिए जरूरी हैं ---

    # ऑटोमैटिक सिंक बटन के लिए (जो automation.py चलाएगा)
    path('sync-data/', views.sync_and_clean_data, name='sync_and_clean_data'),

    # मैन्युअल CSV अपलोड बटन के लिए
    path('manual-upload/', views.manual_csv_upload, name='manual_csv_upload'),

    # डेटा रिसेट करने के लिए
    path('reset-data/', views.reset_attendance_data, name='reset_attendance_data'),

    # प्रीमियम एक्टिवेशन के लिए (UTR Submission)
    path('submit-utr/', views.submit_utr, name='submit_utr'),
]
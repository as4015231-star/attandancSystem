from django.contrib import admin
from django.urls import path
from core import views  # सुनिश्चित करें कि आपके ऐप का नाम 'core' ही है

urlpatterns = [
    # एडमिन पैनल
    path('admin/', admin.site.urls),

    # मुख्य सर्च और अटेंडेंस (Home Page)
    path('', views.search_attendance, name='search'),

    # ऑथेंटिकेशन (Login/Logout/Signup)
    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'), # अब यह आपके कस्टम फंक्शन को कॉल करेगा
    path('logout/', views.logout_view, name='logout'), # अब यह आपके कस्टम फंक्शन को कॉल करेगा

    # पासवर्ड रिसेट (Security Check आधारित)
    path('change-password/', views.password_reset_change, name='password_reset'),

    # एडमिन डैशबोर्ड और डेटा कंट्रोल
    path('dashboard/', views.upload_csv, name='admin_dashboard'),
    path('reset-data/', views.reset_attendance_data, name='reset_attendance_data'),
]
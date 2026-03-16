from django.contrib import admin
from django.urls import path, re_path
from core import views
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.search_attendance, name='search'),

    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    path('change-password/', views.password_reset_change, name='password_reset'),
    path('payment/', views.payment_page, name='payment_page'),

    # --- एडमिन कंट्रोल सेंटर ---
    path('manage-users/', views.user_management, name='user_management'),
    # FIXED: यहाँ पर गायब लाइन वापस जोड़ दी गई है
    path('toggle-status/<int:profile_id>/<str:action>/', views.toggle_user_status, name='toggle_user_status'),

    path('bulk-verify/', views.bulk_verify_utr, name='bulk_verify_utr'),
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('sync-data/', views.sync_and_clean_data, name='sync_and_clean_data'),
    path('manual-upload/', views.manual_csv_upload, name='manual_csv_upload'),
    path('reset-data/', views.reset_attendance_data, name='reset_attendance_data'),
    path('check-utr/', views.check_utr_exists, name='check_utr_exists'),
    path('analytics/', views.user_analytics_report, name='analytics'),
    path('analytics/export/', views.export_analytics_csv, name='export_analytics'),
    path('manage-qr/', views.manage_qr_page, name='manage_qr'),

    path('feedback/', views.feedback_view, name='user_feedback'),
    path('admin-inbox/', views.admin_feedback_inbox, name='admin_feedback_inbox'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
else:
    urlpatterns += [
        re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
        re_path(r'^static/(?P<path>.*)$', serve, {'document_root': settings.STATIC_ROOT}),
    ]
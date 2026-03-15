from pathlib import Path
import os

# 1. Base Directory
BASE_DIR = Path(__file__).resolve().parent.parent

# 2. Security
# ऑनलाइन जाते समय अपनी असली SECRET_KEY का उपयोग करें
SECRET_KEY = 'django-insecure-z00l8fdofnmb(e&(_di6*dnab2*6i4l(6b*dl061@q!i$+z2!h'

# लाइव वेबसाइट के लिए DEBUG को False रखना अनिवार्य है
DEBUG = False

# यहाँ अपना असली डोमेन नाम (जैसे 'attendance.com') जरूर जोड़ें
ALLOWED_HOSTS = ['*']

# 3. Application Definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django_user_agents',
    'core',
]

# 4. Middleware
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    # सर्वर पर स्टेटिक फाइल्स के लिए WhiteNoise अच्छा विकल्प है (यदि इंस्टॉल करें)
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'django_user_agents.middleware.UserAgentMiddleware',
    'core.middleware.UserTrackingMiddleware',
]

ROOT_URLCONF = 'AttendancSystem.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.feedback_notifications',
            ],
        },
    },
]

WSGI_APPLICATION = 'AttendancSystem.wsgi.application'

# 5. Database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# 6. Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True

# 7. Static & Media Files [Updated for Production]
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
# सर्वर पर सभी स्टेटिक फाइल्स इस फोल्डर में जमा होंगी
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

LOGIN_URL = 'login'

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# 8. Extra Settings
DATA_UPLOAD_MAX_NUMBER_FIELDS = 200000
SESSION_EXPIRE_AT_BROWSER_CLOSE = False

# 9. Security Headers (नई सुरक्षा लाइन्स जो मैंने जोड़ी हैं)
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
# यदि आपकी साइट पर SSL (https) है, तो नीचे की लाइन्स को अन-कमेंट करें
# SESSION_COOKIE_SECURE = True
# CSRF_COOKIE_SECURE = True

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
import time
import os
import pandas as pd
from datetime import datetime, timedelta
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import django
from django.utils import timezone

# --- DJANGO SETUP ---
# चूँकि फाइल अब 'core' फोल्डर के अंदर है, हमें बेस डायरेक्टरी सेट करनी होगी
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'AttendancSystem.settings')
django.setup()

from core.models import AttendanceRecord

# --- सेटिंग्स ---
TABLEAU_USER = "UP_Field_Ops"
TABLEAU_PASS = "Upfieldops@123"
# डाउनलोड उसी फोल्डर में होगा जहाँ manage.py है
DOWNLOAD_DIR = BASE_DIR


def get_dynamic_url():
    base = "https://tableau.emri.in/views/UPMISReportsField_Ops/AttendanceRawdata.csv?District=JALAUN&Date="
    dates = [(datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(5)]
    return base + ",".join(dates)


def run_automation():
    url = get_dynamic_url()
    print(f"प्रक्रिया शुरू हो रही है: {url}")

    options = webdriver.ChromeOptions()
    # बिना विंडो खोले चलाने के लिए (Optional: headless)
    # options.add_argument("--headless")

    prefs = {"download.default_directory": DOWNLOAD_DIR}
    options.add_experimental_option("prefs", prefs)

    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    wait = WebDriverWait(driver, 30)

    try:
        driver.get(url)
        # लॉगिन प्रक्रिया
        username_field = wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder='Username'], input[type='text']")))
        username_field.send_keys(TABLEAU_USER)

        driver.find_element(By.CSS_SELECTOR, "input[placeholder='Password'], input[type='password']").send_keys(
            TABLEAU_PASS)

        wait.until(EC.element_to_be_clickable((By.XPATH, "//button[contains(., 'Sign In')]"))).click()

        print("लॉगिन सफल। डाउनलोड का इंतज़ार (45 Seconds)...")
        # Tableau फाइल जनरेट करने में समय लेता है
        time.sleep(45)

        raw_file = os.path.join(DOWNLOAD_DIR, "AttendanceRawdata.csv")

        if os.path.exists(raw_file):
            process_and_finalize(raw_file)
        else:
            print(f"त्रुटि: {raw_file} नहीं मिली। शायद डाउनलोड फोल्डर अलग है या डाउनलोड धीमा है।")

    except Exception as e:
        print(f"स्वचालन विफल: {e}")
    finally:
        driver.quit()


def process_and_finalize(input_file):
    print("डेटा प्रोसेसिंग और डेटाबेस अपडेट शुरू...")
    try:
        df = pd.read_csv(input_file, encoding='utf-8', on_bad_lines='skip')
    except UnicodeDecodeError:
        df = pd.read_csv(input_file, encoding='latin-1', on_bad_lines='skip')

    # बैकअप के लिए प्रोसेस्ड डेटा सेव करें
    df.to_csv(os.path.join(DOWNLOAD_DIR, "processed_data.csv"), index=False)

    success_count = 0
    error_count = 0

    for _, row in df.iterrows():
        try:
            # 1. Date Handling (NOT NULL Error से बचने के लिए)
            raw_date = row.iloc[0]
            clean_date = pd.to_datetime(raw_date, errors='coerce').date()
            if pd.isnull(clean_date):
                clean_date = timezone.now().date()  # अगर डेट गायब है तो आज की डेट

            # 2. Designation (Index 1)
            desig = str(row.iloc[1]).strip().upper() if not pd.isnull(row.iloc[1]) else "PILOT"

            # 3. Employee Name (Index 8)
            emp_name = str(row.iloc[8]).strip() if not pd.isnull(row.iloc[8]) else "Unknown"

            # 4. Employee ID (Index 11)
            emp_id = str(row.iloc[11]).split('.')[0].strip() if not pd.isnull(row.iloc[11]) else "0"

            # 5. Shift Type (Index 16)
            shift_val = str(row.iloc[16]).strip().capitalize() if not pd.isnull(row.iloc[16]) else "Day"

            # 6. Vehicle Number (Index 19)
            v_num = str(row.iloc[19]).strip().upper() if not pd.isnull(row.iloc[19]) else "NA"
            if v_num.endswith('.0'): v_num = v_num[:-2]

            # डेटाबेस अपडेट (Duplicate रोकने के लिए update_or_create)
            AttendanceRecord.objects.update_or_create(
                date=clean_date,
                employee_id=emp_id,
                shift_type=shift_val,
                defaults={
                    'vehicle_number': v_num,
                    'designation': desig,
                    'employee_name': emp_name,
                }
            )
            success_count += 1

        except Exception as e:
            error_count += 1
            continue

    print(f"\n--- सिंक रिपोर्ट ---")
    print(f"सफलता: {success_count} रिकॉर्ड्स अपडेट हुए।")
    print(f"विफल: {error_count} रिकॉर्ड्स (डेटा की कमी के कारण)।")
    print(f"समय: {datetime.now().strftime('%d-%m-%Y %I:%M:%S %p')}")

    # फाइल सफाई
    if os.path.exists(input_file):
        os.remove(input_file)
        print("Raw file deleted from server.")


if __name__ == "__main__":
    run_automation()
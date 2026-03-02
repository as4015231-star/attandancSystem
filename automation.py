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

# --- DJANGO SETUP ---
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'AttendancSystem.settings')
django.setup()
from core.models import AttendanceRecord

# --- सेटिंग्स ---
TABLEAU_USER = "UP_Field_Ops"
TABLEAU_PASS = "Upfieldops@123"
DOWNLOAD_DIR = os.getcwd()

def get_dynamic_url():
    base = "https://tableau.emri.in/views/UPMISReportsField_Ops/AttendanceRawdata.csv?District=JALAUN&Date="
    dates = [(datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(5)]
    return base + ",".join(dates)

def run_automation():
    url = get_dynamic_url()
    print(f"प्रक्रिया शुरू हो रही है: {url}")
    options = webdriver.ChromeOptions()
    prefs = {"download.default_directory": DOWNLOAD_DIR}
    options.add_experimental_option("prefs", prefs)

    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    wait = WebDriverWait(driver, 30)

    try:
        driver.get(url)
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder='Username'], input[type='text']"))).send_keys(TABLEAU_USER)
        driver.find_element(By.CSS_SELECTOR, "input[placeholder='Password'], input[type='password']").send_keys(TABLEAU_PASS)
        wait.until(EC.element_to_be_clickable((By.XPATH, "//button[contains(., 'Sign In')]"))).click()

        print("लॉगिन सफल। डाउनलोड का इंतज़ार...")
        time.sleep(30)

        raw_file = "AttendanceRawdata.csv"
        if os.path.exists(raw_file):
            process_and_finalize(raw_file)
        else:
            print("त्रुटि: AttendanceRawdata.csv डाउनलोड नहीं हुई।")
    except Exception as e:
        print(f"स्वचालन विफल: {e}")
    finally:
        driver.quit()

def process_and_finalize(input_file):
    print("डेटा प्रोसेसिंग शुरू (Final Index Verification)...")
    try:
        df = pd.read_csv(input_file, encoding='utf-8', on_bad_lines='skip')
    except UnicodeDecodeError:
        df = pd.read_csv(input_file, encoding='latin-1', on_bad_lines='skip')

    df.to_csv("processed_data.csv", index=False)
    success_count = 0

    for _, row in df.iterrows():
        try:
            # --- आपके image_0b35d4.png के अनुसार सटीक इंडेक्स मैपिंग ---

            # 1. Date (Column A -> Index 0)
            clean_date = pd.to_datetime(row.iloc[0]).date()

            # 2. Designation (Column B -> Index 1)
            desig = str(row.iloc[1]).strip().upper()

            # 3. Employee Name (Column I -> Index 8)
            # यहाँ असली नाम है, Index 7 पर केवल प्रोजेक्ट कोड '102' है
            emp_name = str(row.iloc[8]).strip()

            # 4. Employee ID (Column L -> Index 11)
            # यहाँ असली GID है, Index 10 पर समय है
            emp_id = str(row.iloc[11]).split('.')[0].strip()

            # 5. Shift Type (Column Q -> Index 16)
            # नोट: Index 15 पर 'Valid' है, Index 16 पर 'Day/Night' है
            shift_val = str(row.iloc[16]).strip().capitalize()

            # 6. Vehicle Number (Column T -> Index 19)
            v_num = str(row.iloc[19]).strip().upper()
            if v_num.endswith('.0'): v_num = v_num[:-2]

            # डेटाबेस अपडेट
            AttendanceRecord.objects.update_or_create(
                date=clean_date,
                vehicle_number=v_num,
                shift_type=shift_val,
                designation=desig,
                defaults={
                    'employee_id': emp_id,
                    'employee_name': emp_name,
                }
            )
            success_count += 1
        except Exception as e:
            continue

    print(f"\n--- सिंक रिपोर्ट ---")
    print(f"सफलता: {success_count} रिकॉर्ड्स सटीक डेटा के साथ अपडेट हुए।")
    print(f"समय: {datetime.now().strftime('%d-%m-%Y %H:%M:%S')}")

    if os.path.exists(input_file):
        os.remove(input_file)
        print("Raw file deleted.")

if __name__ == "__main__":
    run_automation()
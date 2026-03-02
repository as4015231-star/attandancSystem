from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import time

driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()))

try:
    print("Tableau लॉगिन पेज लोड हो रहा है...")
    # आपके स्क्रीनशॉट (72) के आधार पर सही URL
    driver.get("https://tableau.emri.in/#/signin")

    wait = WebDriverWait(driver, 30)

    print("यूजरनाम बॉक्स का इंतज़ार कर रहा हूँ...")

    # Tableau अक्सर इनपुट को ढूँढने में समय लेता है
    # हम 'Username' लेबल के नीचे वाले इनपुट को टारगेट कर रहे हैं
    username_field = wait.until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder='Username'], input[type='text']")))
    username_field.send_keys("UP_Field_Ops")
    print("Username टाइप हो गया!")

    password_field = driver.find_element(By.CSS_SELECTOR, "input[placeholder='Password'], input[type='password']")
    password_field.send_keys("TestPassword123")
    print("Password टाइप हो गया!")

    # 'Sign In' बटन पर क्लिक
    login_btn = wait.until(EC.element_to_be_clickable((By.XPATH, "//button[contains(., 'Sign In')]")))
    print("Sign In बटन मिल गया!")
    # login_btn.click() # अभी इसे कमेंट रहने दें, पहले सिर्फ चेक करें

except Exception as e:
    print(f"एरर आया: {e}")
    driver.save_screenshot("debug_screenshot.png")

finally:
    time.sleep(10)
    driver.quit()
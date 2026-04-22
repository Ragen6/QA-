from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time

LOGIN_URL = "http://localhost:8000/login"
EMAIL = "superadmin@example.com"
PASSWORD = "password123"
WAIT_SECONDS = 10
POLL_SECONDS = 2


def find_visible_element(driver, locators):
    for by, value in locators:
        elements = driver.find_elements(by, value)
        for element in elements:
            if element.is_displayed():
                return element
    return None


def wait_for_new_login_ui(driver):
    WebDriverWait(driver, WAIT_SECONDS).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "form[action='http://localhost:8000/login']"))
    )
    WebDriverWait(driver, WAIT_SECONDS).until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, "input#email[name='email']"))
    )
    WebDriverWait(driver, WAIT_SECONDS).until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, "input#password[name='password']"))
    )
    WebDriverWait(driver, WAIT_SECONDS).until(
        EC.visibility_of_element_located((By.XPATH, "//button[@type='submit' and normalize-space()='Sign In']"))
    )


def is_login_page_visible(driver):
    return bool(
        find_visible_element(
            driver,
            [
                (By.CSS_SELECTOR, "form[action='http://localhost:8000/login']"),
                (By.CSS_SELECTOR, "input#email[name='email']"),
                (By.CSS_SELECTOR, "input#password[name='password']"),
                (By.XPATH, "//button[@type='submit' and normalize-space()='Sign In']"),
            ],
        )
    )


def login_once(driver):
    if LOGIN_URL not in driver.current_url:
        driver.get(LOGIN_URL)

    wait_for_new_login_ui(driver)

    bypass_button = find_visible_element(
        driver,
        [
            (By.CSS_SELECTOR, "form[action='http://localhost:8000/login/bypass'] button"),
            (By.XPATH, "//button[normalize-space()='Bypass Login']"),
            (By.XPATH, "//*[normalize-space()='LOCAL DEV']/following::button[1]"),
        ],
    )

    if bypass_button:
        bypass_button.click()
    else:
        email_input = WebDriverWait(driver, WAIT_SECONDS).until(
            lambda d: find_visible_element(
                d,
                [
                    (By.ID, "email"),
                    (By.NAME, "email"),
                    (By.CSS_SELECTOR, "input[type='email']"),
                    (By.CSS_SELECTOR, "input[placeholder='name@inventory.com']"),
                ],
            )
        )
        password_input = WebDriverWait(driver, WAIT_SECONDS).until(
            lambda d: find_visible_element(
                d,
                [
                    (By.ID, "password"),
                    (By.NAME, "password"),
                    (By.CSS_SELECTOR, "input[type='password']"),
                    (By.CSS_SELECTOR, "input[placeholder='Enter your password']"),
                ],
            )
        )

        email_input.clear()
        email_input.send_keys(EMAIL)

        password_input.clear()
        password_input.send_keys(PASSWORD)

        submit_button = WebDriverWait(driver, WAIT_SECONDS).until(
            lambda d: find_visible_element(
                d,
                [
                    (By.XPATH, "//button[@type='submit' and normalize-space()='Sign In']"),
                    (By.CSS_SELECTOR, "button[type='submit']"),
                ],
            )
        )
        if submit_button.is_enabled():
            submit_button.click()
        else:
            password_input.send_keys(Keys.ENTER)

    try:
        WebDriverWait(driver, WAIT_SECONDS).until(lambda d: not is_login_page_visible(d))
        print(f"Login submitted successfully. Current URL: {driver.current_url}")
    except TimeoutException:
        print("Login was submitted, but the page did not leave the login form within 10 seconds.")


driver = webdriver.Chrome()

try:
    driver.get(LOGIN_URL)
    login_once(driver)
    print("Watching for logout. Press Ctrl+C to stop.")

    while True:
        if is_login_page_visible(driver):
            print("Login page detected again. Signing in...")
            login_once(driver)
        time.sleep(POLL_SECONDS)
except KeyboardInterrupt:
    print("Stopped auto-login watcher.")
finally:
    driver.quit()

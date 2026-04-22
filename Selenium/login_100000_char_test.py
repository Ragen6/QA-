from pathlib import Path
import shutil
import tempfile
import time

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

LOGIN_URL = "http://localhost:8000/login"
HOME_URL = "http://localhost:8000/"
WAIT_SECONDS = 15

EMAIL_TOTAL_LENGTH = 100000
PASSWORD_LENGTH = 100000

PROTECTION_TEST_DURATION_SECONDS = 30
PROTECTION_TEST_PAUSE_SECONDS = 0.8
TEST_USERS = {
    "1": ("superadmin", "superadmin@example.com"),
    "2": ("admin", "admin@example.com"),
    "3": ("employee", "employee@example.com"),
}

RATE_LIMIT_KEYWORDS = [
    "too many",
    "try again",
    "wait",
    "rate limit",
    "slow down",
    "temporarily locked",
    "locked",
    "blocked",
    "throttle",
]

ERROR_MESSAGE_SELECTORS = [
    (By.CSS_SELECTOR, "[role='alert']"),
    (By.CSS_SELECTOR, ".text-red-500"),
    (By.CSS_SELECTOR, ".text-red-600"),
    (By.CSS_SELECTOR, ".text-red-700"),
    (By.CSS_SELECTOR, ".bg-red-50"),
    (By.CSS_SELECTOR, ".border-red-200"),
    (By.CSS_SELECTOR, ".alert"),
    (By.CSS_SELECTOR, ".invalid-feedback"),
]


def create_driver():
    return create_driver_with_profile()


def create_driver_with_profile(user_data_dir=None):
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    if user_data_dir:
        options.add_argument(f"--user-data-dir={user_data_dir}")
    return webdriver.Chrome(options=options)


def build_long_email(total_length):
    domain = "@loadtest.local"
    local_length = max(1, total_length - len(domain))
    return ("a" * local_length) + domain


def get_visible(driver, by, value):
    return WebDriverWait(driver, WAIT_SECONDS).until(
        EC.visibility_of_element_located((by, value))
    )


def get_login_elements(driver):
    email_input = get_visible(driver, By.CSS_SELECTOR, "input#email[name='email']")
    password_input = get_visible(driver, By.CSS_SELECTOR, "input#password[name='password']")
    submit_button = get_visible(
        driver,
        By.XPATH,
        "//button[@type='submit' and normalize-space()='Sign In']",
    )
    return email_input, password_input, submit_button


def get_remember_checkbox(driver):
    return get_visible(driver, By.CSS_SELECTOR, "input[type='checkbox'][name='remember']")


def wait_for_authenticated_shell(driver):
    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: "login" not in (d.current_url or "").lower()
    )
    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: any(
            element.is_displayed()
            for element in d.find_elements(By.CSS_SELECTOR, "[data-sidebar-logout]")
        )
    )


def wait_for_login_page(driver):
    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: "login" in (d.current_url or "").lower()
    )
    get_login_elements(driver)


def login_with_credentials(driver, email_address, password, remember=False):
    driver.get(LOGIN_URL)
    email_input, password_input, submit_button = get_login_elements(driver)

    email_input.clear()
    email_input.send_keys(email_address)
    password_input.clear()
    password_input.send_keys(password)

    remember_checkbox = get_remember_checkbox(driver)
    if remember_checkbox.is_selected() != remember:
        remember_checkbox.click()

    submit_button.click()
    wait_for_authenticated_shell(driver)


def logout_current_user(driver):
    logout_button = get_visible(driver, By.CSS_SELECTOR, "[data-sidebar-logout]")
    logout_button.click()

    confirm_button = get_visible(
        driver,
        By.CSS_SELECTOR,
        "[data-app-modal-confirm]",
    )
    confirm_button.click()
    wait_for_login_page(driver)


def set_input_value(driver, element, value):
    driver.execute_script(
        """
        const input = arguments[0];
        const newValue = arguments[1];
        input.focus();
        input.value = newValue;
        input.dispatchEvent(new Event('input', { bubbles: true }));
        input.dispatchEvent(new Event('change', { bubbles: true }));
        """,
        element,
        value,
    )


def read_visible_error_messages(driver):
    messages = []
    seen = set()

    for by, value in ERROR_MESSAGE_SELECTORS:
        for element in driver.find_elements(by, value):
            if not element.is_displayed():
                continue
            text = " ".join((element.text or "").split())
            if text and text not in seen:
                seen.add(text)
                messages.append(text)

    return messages


def classify_protection(messages):
    combined = " ".join(messages).lower()
    return any(keyword in combined for keyword in RATE_LIMIT_KEYWORDS)


def save_screenshot(driver, filename):
    screenshot_path = Path(filename).resolve()
    driver.save_screenshot(str(screenshot_path))
    return screenshot_path


def run_oversized_input_test():
    long_email = build_long_email(EMAIL_TOTAL_LENGTH)
    long_password = "9" * PASSWORD_LENGTH

    driver = create_driver()

    try:
        driver.get(LOGIN_URL)

        email_input, password_input, submit_button = get_login_elements(driver)

        set_input_value(driver, email_input, long_email)
        set_input_value(driver, password_input, long_password)

        actual_email = email_input.get_attribute("value") or ""
        actual_password = password_input.get_attribute("value") or ""

        print(f"Attempted email length: {len(long_email)}")
        print(f"Actual email length in input: {len(actual_email)}")
        print(f"Attempted password length: {len(long_password)}")
        print(f"Actual password length in input: {len(actual_password)}")

        submit_button.click()

        try:
            WebDriverWait(driver, 5).until(
                lambda d: d.current_url != LOGIN_URL
                or "login" in (d.current_url or "")
                or len((email_input.get_attribute("value") or "")) != len(actual_email)
            )
        except TimeoutException:
            pass

        screenshot_path = save_screenshot(driver, "login_100000_char_result.png")
        print(f"Current URL after submit: {driver.current_url}")
        print(f"Screenshot saved to: {screenshot_path}")

        page_errors = read_visible_error_messages(driver)
        if page_errors:
            print("Possible validation messages found:")
            for error in page_errors[:10]:
                print(f"- {error}")
    finally:
        driver.quit()


def choose_protection_role():
    print("Choose the account for the 30-second protection test:")
    print("1. Superadmin")
    print("2. Admin")
    print("3. Employee")
    choice = input("Enter role number (1-3): ").strip()
    return TEST_USERS.get(choice)


def choose_role_for_test(prompt_text):
    print(prompt_text)
    print("1. Superadmin")
    print("2. Admin")
    print("3. Employee")
    choice = input("Enter role number (1-3): ").strip()
    return TEST_USERS.get(choice)


def run_login_protection_test(user_label, test_email):
    driver = create_driver()
    start_time = time.time()
    attempts = 0
    rate_limit_detected = False
    seen_messages = []
    first_protection_message = ""
    unexpected_success = False

    try:
        driver.get(LOGIN_URL)

        while time.time() - start_time < PROTECTION_TEST_DURATION_SECONDS:
            email_input, password_input, submit_button = get_login_elements(driver)

            attempts += 1
            bad_password = f"wrong-password-{attempts:03d}!"

            email_input.clear()
            email_input.send_keys(test_email)
            password_input.clear()
            password_input.send_keys(bad_password)
            submit_button.click()

            time.sleep(PROTECTION_TEST_PAUSE_SECONDS)

            current_url = (driver.current_url or "").lower()
            messages = read_visible_error_messages(driver)

            for message in messages:
                if message not in seen_messages:
                    seen_messages.append(message)

            if "login" not in current_url:
                unexpected_success = True
                print(
                    f"Unexpected non-login navigation after attempt {attempts}: {driver.current_url}"
                )
                break

            if classify_protection(messages):
                rate_limit_detected = True
                first_protection_message = first_protection_message or messages[0]
                print(f"Protection detected after {attempts} attempts: {messages[0]}")
                break

        screenshot_path = save_screenshot(driver, "login_protection_test_result.png")
        elapsed = round(time.time() - start_time, 2)

        print("\nLogin protection test summary")
        print(f"Duration seconds: {elapsed}")
        print(f"Attempt count: {attempts}")
        print(f"Test role: {user_label}")
        print(f"Test email: {test_email}")
        print(f"Unexpected success: {'yes' if unexpected_success else 'no'}")
        print(f"Protection detected: {'yes' if rate_limit_detected else 'no'}")
        if first_protection_message:
            print(f"First protection message: {first_protection_message}")
        if seen_messages:
            print("Observed messages:")
            for message in seen_messages[:10]:
                print(f"- {message}")
        print(f"Screenshot saved to: {screenshot_path}")
    finally:
        driver.quit()


def run_valid_login_test(user_label, test_email):
    driver = create_driver()
    try:
        login_with_credentials(driver, test_email, "password123", remember=False)
        print(f"Valid login test passed for {user_label}: {test_email} -> {driver.current_url}")
    finally:
        driver.quit()


def run_logout_test(user_label, test_email):
    driver = create_driver()
    try:
        login_with_credentials(driver, test_email, "password123", remember=False)
        logout_current_user(driver)
        print(f"Logout test passed for {user_label}: returned to {driver.current_url}")
    finally:
        driver.quit()


def run_remember_me_test(user_label, test_email):
    profile_dir = tempfile.mkdtemp(prefix="qa-login-profile-")
    first_driver = None
    second_driver = None

    try:
        first_driver = create_driver_with_profile(profile_dir)
        login_with_credentials(first_driver, test_email, "password123", remember=True)
        print(f"Remember me login step passed for {user_label}: {test_email}")
        first_driver.quit()
        first_driver = None

        second_driver = create_driver_with_profile(profile_dir)
        second_driver.get(HOME_URL)
        wait_for_authenticated_shell(second_driver)
        print(f"Remember me persistence test passed for {user_label}: session survived browser restart")
    finally:
        if first_driver:
            first_driver.quit()
        if second_driver:
            second_driver.quit()
        shutil.rmtree(profile_dir, ignore_errors=True)


def choose_mode():
    print("Choose a login stress test:")
    print("1. 100000-character input test")
    print("2. 30-second login protection test")
    print("3. Valid login by role")
    print("4. Logout test by role")
    print("5. Remember me test by role")
    print("6. Exit")
    return input("Enter test number (1-6): ").strip()


def main():
    while True:
        choice = choose_mode()

        if choice == "1":
            run_oversized_input_test()
        elif choice == "2":
            selected_user = choose_protection_role()
            if not selected_user:
                print("Invalid role choice. Please enter 1, 2, or 3.")
                continue
            user_label, test_email = selected_user
            run_login_protection_test(user_label, test_email)
        elif choice == "3":
            selected_user = choose_role_for_test("Choose the account for the valid login test:")
            if not selected_user:
                print("Invalid role choice. Please enter 1, 2, or 3.")
                continue
            user_label, test_email = selected_user
            run_valid_login_test(user_label, test_email)
        elif choice == "4":
            selected_user = choose_role_for_test("Choose the account for the logout test:")
            if not selected_user:
                print("Invalid role choice. Please enter 1, 2, or 3.")
                continue
            user_label, test_email = selected_user
            run_logout_test(user_label, test_email)
        elif choice == "5":
            selected_user = choose_role_for_test("Choose the account for the remember me test:")
            if not selected_user:
                print("Invalid role choice. Please enter 1, 2, or 3.")
                continue
            user_label, test_email = selected_user
            run_remember_me_test(user_label, test_email)
        elif choice == "6":
            print("Exiting login test menu.")
            break
        else:
            print("Invalid choice. Please enter 1, 2, 3, 4, 5, or 6.")

        print()


if __name__ == "__main__":
    main()

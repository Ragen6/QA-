import time

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

LOGIN_URL = "http://127.0.0.1:8000/login"
WAIT_SECONDS = 10
ACTION_DELAY_SECONDS = 0.6
VALID_PASSWORD = "password123"
TEST_USERS = {
    "super admin": "superadmin@example.com",
    "admin": "admin@example.com",
    "employee": "employee@example.com",
}


def create_driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    return webdriver.Chrome(options=options)


def short_pause():
    time.sleep(ACTION_DELAY_SECONDS)


def open_login_page(driver):
    driver.get(LOGIN_URL)
    short_pause()


def wait_visible(driver, by, value):
    return WebDriverWait(driver, WAIT_SECONDS).until(
        EC.visibility_of_element_located((by, value))
    )


def get_email_input(driver):
    return wait_visible(driver, By.CSS_SELECTOR, "input#email[name='email']")


def get_password_input(driver):
    return wait_visible(driver, By.CSS_SELECTOR, "input#password[name='password']")


def get_login_button(driver):
    return wait_visible(
        driver,
        By.XPATH,
        "//button[@type='submit' and normalize-space()='Sign In']",
    )


def get_password_toggle_button(driver):
    return WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: (
            d.find_elements(By.CSS_SELECTOR, "button[data-password-toggle][data-target='password']")
            or d.find_elements(By.CSS_SELECTOR, "button[data-password-toggle]")
        )[0]
    )


def wait_for_successful_login(driver):
    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: d.current_url.rstrip("/") != LOGIN_URL.rstrip("/")
        or "login" not in d.current_url.lower()
    )


def example_valid_login(user_label, email_address):
    driver = create_driver()
    try:
        open_login_page(driver)

        email = get_email_input(driver)
        password = get_password_input(driver)
        login_button = get_login_button(driver)

        short_pause()
        email.send_keys(email_address)
        short_pause()
        password.send_keys(VALID_PASSWORD)
        short_pause()
        login_button.click()

        wait_for_successful_login(driver)
        print(
            f"Valid login test passed for {user_label}: {email_address} -> {driver.current_url}"
        )
    finally:
        driver.quit()


def example_empty_fields_validation():
    driver = create_driver()
    try:
        open_login_page(driver)

        login_button = get_login_button(driver)
        short_pause()
        login_button.click()

        time.sleep(2)
        page_source = driver.page_source.lower()
        assert "email" in page_source or "required" in page_source
        assert "password" in page_source or "required" in page_source
        print("Empty fields validation test passed")
    finally:
        driver.quit()


def example_show_hide_password():
    driver = create_driver()
    try:
        open_login_page(driver)

        password = get_password_input(driver)
        short_pause()
        password.send_keys("mypassword123")

        toggle_icon = get_password_toggle_button(driver)

        assert password.get_attribute("type") == "password"

        short_pause()
        toggle_icon.click()
        time.sleep(1)
        assert password.get_attribute("type") == "text"

        short_pause()
        toggle_icon.click()
        time.sleep(1)
        assert password.get_attribute("type") == "password"

        print("Show/hide password test passed")
    finally:
        driver.quit()


def example_forgot_password_link():
    driver = create_driver()
    try:
        open_login_page(driver)

        forgot_link = wait_visible(driver, By.LINK_TEXT, "Forgot password?")
        short_pause()
        forgot_link.click()

        time.sleep(2)
        current_url = driver.current_url.lower()
        assert "forgot" in current_url or "reset" in current_url
        print("Forgot password navigation test passed")
    finally:
        driver.quit()


def example_bypass_login():
    driver = create_driver()
    try:
        open_login_page(driver)

        bypass_button = wait_visible(
            driver,
            By.XPATH,
            "//button[contains(normalize-space(),'Bypass Login')]",
        )
        short_pause()
        bypass_button.click()

        wait_for_successful_login(driver)
        print(f"Bypass login test passed -> {driver.current_url}")
    finally:
        driver.quit()


def choose_example():
    print("Choose a login test example:")
    print("1. Valid login as super admin")
    print("2. Valid login as admin")
    print("3. Valid login as employee")
    print("4. Empty fields validation")
    print("5. Show/hide password")
    print("6. Forgot password link")
    print("7. Bypass login")
    print("8. Exit program")

    return input("Enter example number (1-8): ").strip()


def main():
    while True:
        choice = choose_example()

        if choice == "1":
            example_valid_login("super admin", TEST_USERS["super admin"])
        elif choice == "2":
            example_valid_login("admin", TEST_USERS["admin"])
        elif choice == "3":
            example_valid_login("employee", TEST_USERS["employee"])
        elif choice == "4":
            example_empty_fields_validation()
        elif choice == "5":
            example_show_hide_password()
        elif choice == "6":
            example_forgot_password_link()
        elif choice == "7":
            example_bypass_login()
        elif choice == "8":
            print("Program stopped.")
            break
        else:
            print("Invalid choice. Please enter 1, 2, 3, 4, 5, 6, 7, or 8.")


if __name__ == "__main__":
    main()

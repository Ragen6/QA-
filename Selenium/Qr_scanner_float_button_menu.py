import time
import traceback

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait

LOGIN_URL = "http://127.0.0.1:8000/login"
HOME_URL = "http://127.0.0.1:8000/"
WAIT_SECONDS = 10
ACTION_DELAY_SECONDS = 0.5
KEEP_BROWSER_OPEN = True

LOGIN_EMAIL = "superadmin@example.com"
LOGIN_PASSWORD = "password123"


def create_driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    return webdriver.Chrome(options=options)


def short_pause():
    time.sleep(ACTION_DELAY_SECONDS)


def finish_browser_session(driver):
    if KEEP_BROWSER_OPEN:
        try:
            input("Test finished. Press Enter to close the browser...")
        except EOFError:
            print("Test finished. Browser left open because interactive input is unavailable.")
            return

    driver.quit()


def find_visible_element(driver, locators):
    for by, value in locators:
        elements = driver.find_elements(by, value)
        for element in elements:
            if element.is_displayed():
                return element
    return None


def wait_for_visible(driver, locators):
    return WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: find_visible_element(d, locators)
    )


def wait_for_scanner_fab(driver):
    return wait_for_visible(
        driver,
        [
            (By.CSS_SELECTOR, "button[data-scanner-fab]"),
        ],
    )


def open_login_page(driver):
    driver.get(LOGIN_URL)
    short_pause()


def login_for_scanner_tests(driver):
    open_login_page(driver)

    bypass_button = find_visible_element(
        driver,
        [
            (By.XPATH, "//button[contains(normalize-space(),'Bypass Login')]"),
        ],
    )
    if bypass_button:
        short_pause()
        bypass_button.click()
    else:
        email_input = wait_for_visible(
            driver,
            [
                (By.CSS_SELECTOR, "input#email[name='email']"),
                (By.NAME, "email"),
            ],
        )
        password_input = wait_for_visible(
            driver,
            [
                (By.CSS_SELECTOR, "input#password[name='password']"),
                (By.NAME, "password"),
            ],
        )
        login_button = wait_for_visible(
            driver,
            [
                (By.XPATH, "//button[@type='submit' and normalize-space()='Sign In']"),
            ],
        )

        email_input.clear()
        short_pause()
        email_input.send_keys(LOGIN_EMAIL)
        short_pause()
        password_input.clear()
        short_pause()
        password_input.send_keys(LOGIN_PASSWORD)
        short_pause()
        login_button.click()

    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: "login" not in d.current_url.lower()
    )
    short_pause()
    driver.get(HOME_URL)
    short_pause()
    wait_for_scanner_fab(driver)


def is_speed_dial_open(driver):
    return driver.execute_script(
        """
        const dial = document.getElementById('scanner-speed-dial');
        return Boolean(dial && dial.classList.contains('open'));
        """
    )


def wait_for_speed_dial_state(driver, is_open):
    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: is_speed_dial_open(d) == is_open
    )


def is_scanner_action_ready(driver, selector):
    return driver.execute_script(
        """
        const button = document.querySelector(arguments[0]);
        if (!button) return false;
        const styles = window.getComputedStyle(button);
        const rect = button.getBoundingClientRect();
        return styles.opacity !== '0'
            && styles.pointerEvents !== 'none'
            && rect.width > 0
            && rect.height > 0;
        """,
        selector,
    )


def wait_for_scanner_action_ready(driver, selector):
    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: is_scanner_action_ready(d, selector)
    )


def open_scanner_menu(driver):
    fab = wait_for_scanner_fab(driver)
    short_pause()
    fab.click()
    wait_for_speed_dial_state(driver, True)
    wait_for_scanner_action_ready(driver, "button[data-dial-stockin]")
    wait_for_scanner_action_ready(driver, "button[data-dial-stockout]")
    wait_for_scanner_action_ready(driver, "button[data-dial-borrow]")
    short_pause()


def wait_for_modal_state(driver, modal_id, is_open):
    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: d.execute_script(
            """
            const modal = document.getElementById(arguments[0]);
            if (!modal) return false;
            return arguments[1]
                ? !modal.classList.contains('hidden')
                : modal.classList.contains('hidden');
            """,
            modal_id,
            is_open,
        )
    )


def open_scanner_modal(driver, button_selector, modal_id):
    open_scanner_menu(driver)
    action_button = wait_for_visible(driver, [(By.CSS_SELECTOR, button_selector)])
    short_pause()
    action_button.click()
    wait_for_speed_dial_state(driver, False)
    wait_for_modal_state(driver, modal_id, True)
    short_pause()


def close_scanner_modal(driver, modal_id):
    close_button = wait_for_visible(
        driver,
        [
            (By.CSS_SELECTOR, f"#{modal_id} [data-scanner-close]"),
        ],
    )
    short_pause()
    close_button.click()
    wait_for_modal_state(driver, modal_id, False)
    short_pause()


def test_open_scanner_menu():
    driver = create_driver()
    try:
        login_for_scanner_tests(driver)
        assert not is_speed_dial_open(driver)
        open_scanner_menu(driver)
        assert is_speed_dial_open(driver)
        print("Open scanner menu test passed")
    finally:
        finish_browser_session(driver)


def test_stock_in_scanner_modal():
    driver = create_driver()
    try:
        login_for_scanner_tests(driver)
        open_scanner_modal(driver, "button[data-dial-stockin]", "scanner-modal-stockin")
        print("Stock In scanner modal test passed")
    finally:
        finish_browser_session(driver)


def test_stock_out_scanner_modal():
    driver = create_driver()
    try:
        login_for_scanner_tests(driver)
        open_scanner_modal(driver, "button[data-dial-stockout]", "scanner-modal-stockout")
        print("Stock Out scanner modal test passed")
    finally:
        finish_browser_session(driver)


def test_borrow_scanner_modal():
    driver = create_driver()
    try:
        login_for_scanner_tests(driver)
        open_scanner_modal(driver, "button[data-dial-borrow]", "scanner-modal-borrow")
        print("Borrow scanner modal test passed")
    finally:
        finish_browser_session(driver)


def test_escape_closes_scanner_modal():
    driver = create_driver()
    try:
        login_for_scanner_tests(driver)
        open_scanner_modal(driver, "button[data-dial-stockin]", "scanner-modal-stockin")
        driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
        wait_for_modal_state(driver, "scanner-modal-stockin", False)
        print("Escape closes scanner modal test passed")
    finally:
        finish_browser_session(driver)


def choose_test():
    print("Choose a QR scanner float button test:")
    print("1. Open scanner menu")
    print("2. Stock In scanner modal")
    print("3. Stock Out scanner modal")
    print("4. Borrow scanner modal")
    print("5. Escape closes scanner modal")
    print("6. Exit program")
    return input("Enter test number (1-6): ").strip()


def run_test(choice):
    if choice == "1":
        test_open_scanner_menu()
    elif choice == "2":
        test_stock_in_scanner_modal()
    elif choice == "3":
        test_stock_out_scanner_modal()
    elif choice == "4":
        test_borrow_scanner_modal()
    elif choice == "5":
        test_escape_closes_scanner_modal()
    elif choice == "6":
        print("Program stopped.")
        return False
    else:
        print("Invalid choice. Please enter 1, 2, 3, 4, 5, or 6.")

    return True


def main():
    while True:
        choice = choose_test()
        if choice == "6":
            run_test(choice)
            break

        try:
            run_test(choice)
        except Exception:
            traceback.print_exc()


if __name__ == "__main__":
    main()

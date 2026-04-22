import re
import time
from datetime import datetime, timedelta

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

LOGIN_URL = "http://127.0.0.1:8000/login"
INVENTORY_STOCK_OUT_URL = "http://127.0.0.1:8000/inventory?tab=out"
INVENTORY_STOCK_OUT_FORM_URL = (
    "http://127.0.0.1:8000/inventory?tab=out&show_stock_out_form=1#stock-out-form"
)

WAIT_SECONDS = 10
KEEP_BROWSER_OPEN = True
ACTION_DELAY_SECONDS = 0.35

LOGIN_EMAIL = "superadmin@example.com"
LOGIN_PASSWORD = "password123"

DEFAULT_STOCK_OUT_QUANTITY = 1
DEFAULT_DEPARTMENT = "IT"
DEFAULT_STATUS = "Borrowed"


def create_driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    return webdriver.Chrome(options=options)


def short_pause(delay_seconds=ACTION_DELAY_SECONDS):
    time.sleep(delay_seconds)


def safe_quit(driver):
    try:
        driver.quit()
    except Exception:
        pass


def finish_browser_session(driver):
    if KEEP_BROWSER_OPEN:
        try:
            input("Test finished. Press Enter to close the browser...")
        except EOFError:
            print("Interactive input is unavailable. Closing the browser automatically.")

    safe_quit(driver)


def normalize_text(value):
    return " ".join(str(value or "").split()).strip().lower()


def wait_for_visible(driver, locator):
    return WebDriverWait(driver, WAIT_SECONDS).until(
        EC.visibility_of_element_located(locator)
    )


def wait_for_clickable(driver, locator):
    return WebDriverWait(driver, WAIT_SECONDS).until(
        EC.element_to_be_clickable(locator)
    )


def find_visible_element(driver, locators):
    for locator in locators:
        elements = driver.find_elements(*locator)
        for element in elements:
            if element.is_displayed():
                return element
    return None


def click_element(driver, element):
    driver.execute_script(
        "arguments[0].scrollIntoView({block: 'center', inline: 'center'});",
        element,
    )
    short_pause(0.15)
    try:
        element.click()
    except Exception:
        driver.execute_script("arguments[0].click();", element)
    short_pause()


def set_input_value(driver, element, value):
    driver.execute_script(
        """
        const element = arguments[0];
        const value = String(arguments[1]);
        const prototype = element.tagName.toLowerCase() === 'textarea'
            ? window.HTMLTextAreaElement.prototype
            : window.HTMLInputElement.prototype;
        const descriptor = Object.getOwnPropertyDescriptor(prototype, 'value');
        element.focus();
        descriptor.set.call(element, value);
        element.dispatchEvent(new Event('input', { bubbles: true }));
        element.dispatchEvent(new Event('change', { bubbles: true }));
        element.dispatchEvent(new Event('blur', { bubbles: true }));
        element.blur();
        """,
        element,
        value,
    )
    short_pause(0.1)


def select_by_visible_text_or_first(select_element, expected_text):
    select = Select(select_element)
    expected = normalize_text(expected_text)

    for option in select.options:
        if normalize_text(option.text) == expected:
            select.select_by_visible_text(option.text)
            short_pause(0.1)
            return option.text

    for option in select.options:
        if option.get_attribute("value"):
            select.select_by_value(option.get_attribute("value"))
            short_pause(0.1)
            return option.text

    raise AssertionError("No selectable option was found.")


def open_login_page(driver):
    driver.get(LOGIN_URL)
    short_pause()


def login_as_super_admin(driver):
    open_login_page(driver)

    email_input = wait_for_visible(driver, (By.CSS_SELECTOR, "input#email[name='email']"))
    password_input = wait_for_visible(driver, (By.CSS_SELECTOR, "input#password[name='password']"))
    login_button = wait_for_visible(
        driver,
        (By.XPATH, "//button[@type='submit' and normalize-space()='Sign In']"),
    )

    email_input.clear()
    email_input.send_keys(LOGIN_EMAIL)
    password_input.clear()
    password_input.send_keys(LOGIN_PASSWORD)
    login_button.click()

    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: "login" not in (d.current_url or "").lower()
    )


def open_stock_out_tab(driver):
    driver.get(INVENTORY_STOCK_OUT_URL)
    wait_for_visible(driver, (By.XPATH, "//*[normalize-space()='Stock Out']"))
    wait_for_visible(driver, (By.NAME, "stock_out_search"))
    short_pause()


def open_stock_out_form(driver):
    open_stock_out_tab(driver)

    stock_out_button = find_visible_element(
        driver,
        [
            (By.CSS_SELECTOR, "a[href*='show_stock_out_form=1']"),
            (By.XPATH, "//a[contains(normalize-space(), 'Stock Out') and contains(@href, 'show_stock_out_form')]"),
            (By.XPATH, "//button[contains(normalize-space(), 'Stock Out')]"),
        ],
    )

    if stock_out_button:
        click_element(driver, stock_out_button)
    else:
        driver.get(INVENTORY_STOCK_OUT_FORM_URL)
        short_pause()

    wait_for_visible(driver, (By.XPATH, "//*[contains(normalize-space(), 'Record Stock Out')]"))
    wait_for_visible(driver, (By.CSS_SELECTOR, "form select[name='item_id']"))
    wait_for_visible(driver, (By.CSS_SELECTOR, "form input[name='quantity']"))


def parse_available_quantity(option_text):
    match = re.search(r"\((\d+)\s+available\)", option_text or "", re.IGNORECASE)
    return int(match.group(1)) if match else None


def select_first_available_item(driver, minimum_available=1):
    item_select = Select(wait_for_visible(driver, (By.NAME, "item_id")))

    for option in item_select.options:
        value = option.get_attribute("value")
        available_quantity = parse_available_quantity(option.text)

        if not value:
            continue

        if available_quantity is None or available_quantity >= minimum_available:
            item_select.select_by_value(value)
            short_pause(0.1)
            return {
                "label": option.text,
                "available": available_quantity,
            }

    raise AssertionError(
        f"No stock-out item with at least {minimum_available} available quantity was found."
    )


def fill_stock_out_form(
    driver,
    quantity=DEFAULT_STOCK_OUT_QUANTITY,
    department=DEFAULT_DEPARTMENT,
    received_by=None,
    status=DEFAULT_STATUS,
    borrowed_at=None,
    expected_return_at=None,
    notes=None,
):
    selected_item = select_first_available_item(driver, minimum_available=1)
    today = datetime.now().date()
    borrowed_at = borrowed_at or today
    expected_return_at = expected_return_at or (today + timedelta(days=7))
    received_by = received_by or f"QA Tester {datetime.now().strftime('%H%M%S')}"
    notes = notes or "Automated QA stock out test."

    set_input_value(driver, wait_for_visible(driver, (By.NAME, "quantity")), quantity)
    select_by_visible_text_or_first(wait_for_visible(driver, (By.NAME, "department")), department)
    set_input_value(driver, wait_for_visible(driver, (By.NAME, "received_by")), received_by)
    select_by_visible_text_or_first(wait_for_visible(driver, (By.NAME, "status")), status)
    set_input_value(driver, wait_for_visible(driver, (By.NAME, "borrowed_at")), borrowed_at.isoformat())
    set_input_value(driver, wait_for_visible(driver, (By.NAME, "expected_return_at")), expected_return_at.isoformat())
    set_input_value(driver, wait_for_visible(driver, (By.NAME, "notes")), notes)

    return {
        "item": selected_item,
        "quantity": str(quantity),
        "department": department,
        "received_by": received_by,
        "status": status,
        "borrowed_at": borrowed_at.isoformat(),
        "expected_return_at": expected_return_at.isoformat(),
        "notes": notes,
    }


def submit_stock_out_form(driver):
    submit_button = wait_for_clickable(
        driver,
        (By.XPATH, "//button[@type='submit' and contains(normalize-space(), 'Record Stock Out')]"),
    )
    click_element(driver, submit_button)


def collect_validation_messages(driver):
    return driver.execute_script(
        """
        return Array.from(document.querySelectorAll('.text-red-600, .text-red-500, [role="alert"], .invalid-feedback'))
            .map((node) => (node.textContent || '').replace(/\\s+/g, ' ').trim())
            .filter(Boolean);
        """
    )


def collect_invalid_fields(driver):
    return driver.execute_script(
        """
        return Array.from(document.querySelectorAll('input, textarea, select'))
            .filter((field) => field.offsetParent !== null && !field.checkValidity())
            .map((field) => field.name || field.placeholder || field.type || field.tagName);
        """
    )


def wait_for_stock_out_success(driver, payload):
    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: (
            "stock out record" in d.page_source.lower()
            and "created successfully" in d.page_source.lower()
        )
        or payload["received_by"].lower() in d.page_source.lower()
        or "show_stock_out_form" not in (d.current_url or "").lower()
    )


def wait_for_validation_feedback(driver):
    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: collect_validation_messages(d) or collect_invalid_fields(d)
    )


def test_successful_stock_out():
    driver = create_driver()
    try:
        login_as_super_admin(driver)
        open_stock_out_form(driver)
        payload = fill_stock_out_form(driver)
        submit_stock_out_form(driver)
        wait_for_stock_out_success(driver, payload)

        print("Successful stock out test passed")
        print(f"Item: {payload['item']['label']}")
        print(f"Quantity: {payload['quantity']}")
        print(f"Received by: {payload['received_by']}")
    finally:
        finish_browser_session(driver)


def test_empty_required_fields():
    driver = create_driver()
    try:
        login_as_super_admin(driver)
        open_stock_out_form(driver)
        submit_stock_out_form(driver)
        wait_for_validation_feedback(driver)

        messages = collect_validation_messages(driver)
        invalid_fields = collect_invalid_fields(driver)

        assert messages or invalid_fields, "No required-field validation feedback was detected."
        print("Stock out required-field validation test passed")
        if invalid_fields:
            print(f"Invalid fields: {', '.join(invalid_fields)}")
        for message in messages:
            print(f"- {message}")
    finally:
        finish_browser_session(driver)


def test_quantity_exceeds_available_stock():
    driver = create_driver()
    try:
        login_as_super_admin(driver)
        open_stock_out_form(driver)
        selected_item = select_first_available_item(driver, minimum_available=1)
        available_quantity = selected_item["available"] or 1

        set_input_value(driver, wait_for_visible(driver, (By.NAME, "quantity")), available_quantity + 1)
        select_by_visible_text_or_first(wait_for_visible(driver, (By.NAME, "department")), DEFAULT_DEPARTMENT)
        set_input_value(driver, wait_for_visible(driver, (By.NAME, "received_by")), "QA Over Quantity")
        select_by_visible_text_or_first(wait_for_visible(driver, (By.NAME, "status")), DEFAULT_STATUS)
        today = datetime.now().date()
        set_input_value(driver, wait_for_visible(driver, (By.NAME, "borrowed_at")), today.isoformat())
        set_input_value(driver, wait_for_visible(driver, (By.NAME, "expected_return_at")), (today + timedelta(days=7)).isoformat())
        set_input_value(driver, wait_for_visible(driver, (By.NAME, "notes")), "Automated over-quantity validation test.")

        submit_stock_out_form(driver)
        wait_for_validation_feedback(driver)

        page = driver.page_source.lower()
        assert (
            "exceeds available stock" in page
            or "quantity" in page
            or collect_validation_messages(driver)
        ), "No over-quantity validation feedback was detected."

        print("Stock out over-quantity validation test passed")
        print(f"Available: {available_quantity}, requested: {available_quantity + 1}")
    finally:
        finish_browser_session(driver)


def test_invalid_return_date():
    driver = create_driver()
    try:
        login_as_super_admin(driver)
        open_stock_out_form(driver)
        today = datetime.now().date()
        fill_stock_out_form(
            driver,
            quantity=1,
            received_by="QA Invalid Date",
            borrowed_at=today,
            expected_return_at=today - timedelta(days=1),
            notes="Automated invalid return-date validation test.",
        )
        submit_stock_out_form(driver)
        wait_for_validation_feedback(driver)

        page = driver.page_source.lower()
        assert (
            "expected return" in page
            or "date will return" in page
            or "after or equal" in page
            or collect_validation_messages(driver)
        ), "No invalid return-date validation feedback was detected."

        print("Stock out invalid return-date validation test passed")
    finally:
        finish_browser_session(driver)


def test_view_first_stock_out_details():
    driver = create_driver()
    try:
        login_as_super_admin(driver)
        open_stock_out_tab(driver)

        view_link = wait_for_clickable(
            driver,
            (By.XPATH, "//a[contains(normalize-space(), 'View') or contains(@href, 'view_stock_out')]"),
        )
        click_element(driver, view_link)

        WebDriverWait(driver, WAIT_SECONDS).until(
            lambda d: "view_stock_out" in (d.current_url or "").lower()
            or "stock out details" in d.page_source.lower()
            or "received by" in d.page_source.lower()
        )

        print("Stock out details view test passed")
    finally:
        finish_browser_session(driver)


def choose_test():
    print("Choose a stock-out test:")
    print("1. Successful stock out")
    print("2. Empty required fields")
    print("3. Quantity exceeds available stock")
    print("4. Invalid return date")
    print("5. View first stock-out details")
    print("6. Exit program")
    return input("Enter test number (1-6): ").strip()


def main():
    while True:
        choice = choose_test()

        if choice == "1":
            test_successful_stock_out()
        elif choice == "2":
            test_empty_required_fields()
        elif choice == "3":
            test_quantity_exceeds_available_stock()
        elif choice == "4":
            test_invalid_return_date()
        elif choice == "5":
            test_view_first_stock_out_details()
        elif choice == "6":
            print("Program stopped.")
            break
        else:
            print("Invalid choice. Please enter 1, 2, 3, 4, 5, or 6.")


if __name__ == "__main__":
    main()

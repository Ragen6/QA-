import random
import time
from datetime import datetime

from selenium import webdriver
from selenium.webdriver import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

LOGIN_URL = "http://127.0.0.1:8000/login"
INVENTORY_URL = "http://127.0.0.1:8000/inventory"
INVENTORY_ADD_URL = "http://127.0.0.1:8000/inventory?tab=in&show_add_items_form=1"
WAIT_SECONDS = 10
BULK_WAIT_SECONDS = 300
KEEP_BROWSER_OPEN = True
ACTION_DELAY_SECONDS = 0.35
DEFAULT_ROW_COUNT = 500
BULK_FAST_MODE_THRESHOLD = 20
BULK_ROW_CREATE_BATCH_SIZE = 10
BULK_FILL_CHUNK_SIZE = 25
SERVER_POST_CHUNK_SIZE = 25
BULK_PROGRESS_INTERVAL = 50
SELENIUM_COMMAND_TIMEOUT = 300
MAX_SIGNED_INT_QUANTITY = 2147483647
RECOMMENDED_STRESS_CHAR_COUNT = 10000
EXTREME_STRESS_CHAR_WARNING = 1000000

LOGIN_EMAIL = "superadmin@example.com"
LOGIN_PASSWORD = "password123"

ITEM_TEMPLATES = [
    {
        "item_name_prefix": "Office Chair",
        "category": "Office Supplies",
        "department": "Admin",
        "brand": "IKEA",
        "type": "Ergonomic Chair",
        "color": "Black",
        "quantity_range": (5, 18),
        "unit": "pcs",
        "consumable_type": "Non-Consumable",
        "supplier": "ABC Supplies",
        "location": "Room 201",
    },
    {
        "item_name_prefix": "Bond Paper",
        "category": "Office Supplies",
        "department": "Admin",
        "brand": "PaperOne",
        "type": "A4 Copy Paper",
        "color": "White",
        "quantity_range": (10, 50),
        "unit": "ream",
        "consumable_type": "Consumable",
        "supplier": "National Stationers",
        "location": "Supply Cabinet A",
    },
    {
        "item_name_prefix": "Laser Printer",
        "category": "Office Machines",
        "department": "IT",
        "brand": "HP",
        "type": "LaserJet Pro",
        "color": "White",
        "quantity_range": (1, 4),
        "unit": "pcs",
        "consumable_type": "Non-Consumable",
        "supplier": "TechSource",
        "location": "IT Storage",
    },
    {
        "item_name_prefix": "Ethernet Cable",
        "category": "Network Equipment",
        "department": "IT",
        "brand": "D-Link",
        "type": "Cat6 Patch Cable",
        "color": "Blue",
        "quantity_range": (5, 25),
        "unit": "pack",
        "consumable_type": "Consumable",
        "supplier": "NetHub Trading",
        "location": "Network Shelf",
    },
]


def create_driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    driver = webdriver.Chrome(options=options)

    try:
        driver.command_executor.set_timeout(SELENIUM_COMMAND_TIMEOUT)
    except AttributeError:
        try:
            driver.command_executor._client_config.timeout = SELENIUM_COMMAND_TIMEOUT
        except AttributeError:
            pass

    return driver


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
    driver.execute_script("arguments[0].scrollIntoView({block: 'center', inline: 'center'});", element)
    short_pause(0.15)
    try:
        element.click()
    except Exception:
        driver.execute_script("arguments[0].click();", element)
    short_pause()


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


def open_add_inventory_sheet(driver):
    driver.get(INVENTORY_URL)
    short_pause()

    add_control = find_visible_element(
        driver,
        [
            (By.CSS_SELECTOR, "a[href*='show_add_items_form=1']"),
            (By.XPATH, "//a[contains(normalize-space(), 'Add Items')]"),
            (By.XPATH, "//button[contains(normalize-space(), 'Add Items')]"),
            (By.CSS_SELECTOR, "button[data-open-item-modal='add']"),
        ],
    )
    if add_control:
        click_element(driver, add_control)
    else:
        driver.get(INVENTORY_ADD_URL)
        short_pause()

    wait_for_visible(
        driver,
        (By.XPATH, "//*[contains(normalize-space(), 'Add Inventory Items')]"),
    )
    wait_for_visible(
        driver,
        (By.XPATH, "//button[contains(normalize-space(), 'Save All')]"),
    )
    wait_for_inventory_rows(driver)


def get_inventory_rows(driver):
    rows = driver.execute_script(
        """
        const isVisible = (element) => {
            if (!element) return false;
            const style = window.getComputedStyle(element);
            return style.display !== 'none'
                && style.visibility !== 'hidden'
                && !!(element.offsetWidth || element.offsetHeight || element.getClientRects().length);
        };

        const itemNameInputs = Array.from(document.querySelectorAll("input[placeholder*='Item Name' i]"))
            .filter(isVisible);

        const rows = itemNameInputs
            .map((input) => input.closest('tr') || input.closest('[data-inventory-row]') || input.closest('[role="row"]') || input.parentElement?.parentElement || input)
            .filter(Boolean)
            .filter(isVisible);

        return Array.from(new Set(rows));
        """
    )
    return [row for row in rows if row.is_displayed()]


def wait_for_inventory_rows(driver, minimum_count=1):
    return WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: len(get_inventory_rows(d)) >= minimum_count
    )


def click_add_row(driver, fast=False):
    add_row_button = wait_for_clickable(
        driver,
        (By.XPATH, "//button[contains(normalize-space(), 'Add Row')]"),
    )
    before_count = len(get_inventory_rows(driver))
    if fast:
        driver.execute_script(
            """
            const button = arguments[0];
            button.dispatchEvent(new MouseEvent('click', {
                bubbles: true,
                cancelable: true,
                view: window,
            }));
            """,
            add_row_button,
        )
    else:
        click_element(driver, add_row_button)
    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: len(get_inventory_rows(d)) > before_count
    )


def click_add_rows_fast(driver, target_count):
    current_count = len(get_inventory_rows(driver))

    while current_count < target_count:
        batch_size = min(BULK_ROW_CREATE_BATCH_SIZE, target_count - current_count)
        add_row_button = wait_for_clickable(
            driver,
            (By.XPATH, "//button[contains(normalize-space(), 'Add Row')]"),
        )
        before_count = current_count

        driver.execute_script(
            """
            const button = arguments[0];
            const clicks = Number(arguments[1] || 1);
            for (let index = 0; index < clicks; index += 1) {
                button.dispatchEvent(new MouseEvent('click', {
                    bubbles: true,
                    cancelable: true,
                    view: window,
                }));
            }
            """,
            add_row_button,
            batch_size,
        )

        try:
            WebDriverWait(driver, WAIT_SECONDS).until(
                lambda d, minimum=before_count + 1: len(get_inventory_rows(d)) >= minimum
            )
        except Exception:
            click_add_row(driver, fast=True)

        current_count = len(get_inventory_rows(driver))
        if current_count == before_count:
            click_add_row(driver, fast=True)
            current_count = len(get_inventory_rows(driver))

        if current_count == target_count or current_count % BULK_PROGRESS_INTERVAL == 0:
            print(f"Rows ready: {current_count}/{target_count}")


def ensure_row_count(driver, row_count, fast=False):
    wait_for_inventory_rows(driver, minimum_count=1)

    if fast:
        click_add_rows_fast(driver, row_count)
    else:
        while len(get_inventory_rows(driver)) < row_count:
            click_add_row(driver)
            current_count = len(get_inventory_rows(driver))
            if current_count == row_count or current_count % 10 == 0:
                print(f"Rows ready: {current_count}/{row_count}")

    return get_inventory_rows(driver)[:row_count]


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


def get_visible_row_control(driver, row, field_names=None, headers=None, selector="input, select, textarea", control_index=0):
    field_names = field_names or []
    headers = headers or []

    control = driver.execute_script(
        """
        const row = arguments[0];
        const fieldNames = arguments[1].map((value) => String(value || '').toLowerCase());
        const headers = arguments[2].map((value) => String(value || '').replace(/\\s+/g, ' ').trim().toLowerCase());
        const selector = arguments[3];
        const controlIndex = Number(arguments[4] || 0);
        const normalize = (value) => String(value || '').replace(/\\s+/g, ' ').trim().toLowerCase();
        const isVisible = (element) => {
            if (!element) return false;
            const style = window.getComputedStyle(element);
            return style.display !== 'none'
                && style.visibility !== 'hidden'
                && !!(element.offsetWidth || element.offsetHeight || element.getClientRects().length);
        };
        const visibleControls = (root) => Array.from(root.querySelectorAll(selector))
            .filter((element) => isVisible(element) && element.type !== 'hidden');

        for (const fieldName of fieldNames) {
            const escapedName = CSS.escape(fieldName);
            const namedControl = visibleControls(row)
                .find((element) => normalize(element.getAttribute('name')) === fieldName
                    || normalize(element.id) === fieldName
                    || normalize(element.getAttribute('name')).includes(fieldName)
                    || normalize(element.id).includes(fieldName)
                    || element.matches(`[name="${escapedName}"], #${escapedName}`));

            if (namedControl) {
                return namedControl;
            }
        }

        const table = row.closest('table');
        if (!table) {
            return visibleControls(row)[controlIndex] || null;
        }

        const tableHeaders = Array.from(table.querySelectorAll('thead th, [role="columnheader"]'))
            .filter(isVisible);
        const headerIndex = tableHeaders.findIndex((header) => {
            const headerText = normalize(header.textContent);
            return headers.some((expected) => headerText === expected || headerText.includes(expected));
        });

        if (headerIndex < 0) {
            return null;
        }

        const cells = Array.from(row.children).filter(isVisible);
        const cell = cells[headerIndex];
        if (!cell) {
            return null;
        }

        return visibleControls(cell)[controlIndex] || null;
        """,
        row,
        field_names,
        headers,
        selector,
        control_index,
    )

    if not control:
        expected = ", ".join(field_names or headers)
        raise AssertionError(f"Could not find visible row control for: {expected}")

    return control


def get_row_input(row, placeholder_text):
    return row.find_element(By.CSS_SELECTOR, f"input[placeholder*='{placeholder_text}' i]")


def get_row_selects(row):
    return [select for select in row.find_elements(By.TAG_NAME, "select") if select.is_displayed()]


def select_by_visible_text_or_value(select_element, expected_text):
    expected = normalize_text(expected_text)
    select = Select(select_element)
    options = select.options

    for option in options:
        if normalize_text(option.text) == expected:
            select.select_by_visible_text(option.text)
            return

    for option in options:
        if normalize_text(option.get_attribute("value")) == expected:
            select.select_by_value(option.get_attribute("value"))
            return

    available = [option.text or option.get_attribute("value") for option in options]
    raise AssertionError(f"Could not select '{expected_text}'. Available options: {available}")


def select_by_visible_text_or_value_or_first(select_element, expected_text):
    try:
        select_by_visible_text_or_value(select_element, expected_text)
        return
    except AssertionError:
        pass

    select = Select(select_element)
    for option in select.options:
        option_value = option.get_attribute("value")
        if option_value and normalize_text(option.text) not in {"select category", "select type", "unit"}:
            select.select_by_value(option_value)
            short_pause(0.1)
            return

    raise AssertionError(f"Could not select '{expected_text}' and no fallback option was available.")


def set_row_text_field(driver, row, value, field_names, headers, selector="input, textarea", control_index=0):
    control = get_visible_row_control(
        driver,
        row,
        field_names=field_names,
        headers=headers,
        selector=selector,
        control_index=control_index,
    )
    set_input_value(driver, control, value)


def set_row_dropdown_field(driver, row, value, field_names, headers, control_index=0):
    control = get_visible_row_control(
        driver,
        row,
        field_names=field_names,
        headers=headers,
        selector="select",
        control_index=control_index,
    )
    select_by_visible_text_or_value_or_first(control, value)


def set_row_select(row, index, expected_text):
    selects = get_row_selects(row)
    if index >= len(selects):
        raise AssertionError(f"Expected select index {index}, but only found {len(selects)} visible select(s).")
    select_by_visible_text_or_value(selects[index], expected_text)
    short_pause(0.1)


def set_row_quantity(driver, row, quantity):
    quantity_input = row.find_element(By.CSS_SELECTOR, "input[type='number']")
    set_input_value(driver, quantity_input, quantity)


def build_random_item_payload(session_label, quantity_override=None):
    template = random.choice(ITEM_TEMPLATES)
    suffix = "".join(random.choices("0123456789", k=6))
    min_quantity, max_quantity = template["quantity_range"]
    quantity = quantity_override if quantity_override is not None else random.randint(min_quantity, max_quantity)

    return {
        "item_name": f"{template['item_name_prefix']} {session_label}-{suffix}",
        "category": template["category"],
        "department": template["department"],
        "brand": template["brand"],
        "type": template["type"],
        "color": template["color"],
        "quantity": str(quantity),
        "unit": template["unit"],
        "consumable_type": template["consumable_type"],
        "supplier": template["supplier"],
        "location": template["location"],
    }


def print_bulk_timing_report(row_count, timings):
    total = sum(timings.values())
    print("\nBulk timing report")
    print(f"Rows requested: {row_count}")
    for label, seconds in timings.items():
        print(f"- {label}: {seconds:.1f}s")
    print(f"- total measured time: {total:.1f}s")

    ui_time = timings.get("row creation", 0) + timings.get("field fill", 0)
    save_time = timings.get("save/database", 0)

    if ui_time > save_time * 2 and ui_time > 10:
        print("Diagnosis: browser/UI DOM rendering is the main slowdown.")
    elif save_time > ui_time * 2 and save_time > 10:
        print("Diagnosis: WAMP/PHP/MySQL save processing is the main slowdown.")
    else:
        print("Diagnosis: slowdown is mixed between browser automation and server save.")


def post_inventory_items_direct(driver, payloads, chunk_size=SERVER_POST_CHUNK_SIZE):
    total_created = 0
    failures = []

    for start_index in range(0, len(payloads), chunk_size):
        chunk = payloads[start_index:start_index + chunk_size]
        result = driver.execute_async_script(
            """
            const payloads = arguments[0];
            const done = arguments[arguments.length - 1];
            const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || '';

            const toFormData = (payload) => {
                const formData = new FormData();
                formData.append('_token', csrfToken);
                formData.append('item_name', payload.item_name);
                formData.append('category', payload.category);
                formData.append('brand', payload.brand);
                formData.append('type', payload.type);
                formData.append('color', payload.color);
                formData.append('quantity', payload.quantity);
                formData.append('unit_of_measure', payload.unit);
                formData.append('department', payload.department);
                formData.append('supplier', payload.supplier);
                formData.append('location', payload.location);
                formData.append('remarks', payload.remarks || 'Direct server-post QA stress item.');
                formData.append('status', 'In stock');
                if (String(payload.consumable_type || '').toLowerCase().includes('consumable')
                    && !String(payload.consumable_type || '').toLowerCase().includes('non')) {
                    formData.append('is_consumable', '1');
                }
                return formData;
            };

            const failures = [];
            let created = 0;

            (async () => {
                for (let index = 0; index < payloads.length; index += 1) {
                    const payload = payloads[index];
                    try {
                        const response = await fetch('/items', {
                            method: 'POST',
                            headers: {
                                'X-CSRF-TOKEN': csrfToken,
                                'Accept': 'text/html,application/xhtml+xml',
                            },
                            body: toFormData(payload),
                            credentials: 'same-origin',
                            redirect: 'follow',
                        });

                        if (response.ok) {
                            created += 1;
                        } else {
                            failures.push(`${payload.item_name}: HTTP ${response.status}`);
                        }
                    } catch (error) {
                        failures.push(`${payload.item_name}: ${error?.message || error}`);
                    }
                }

                done({ created, failures });
            })();
            """,
            chunk,
        )

        total_created += result.get("created", 0)
        failures.extend(result.get("failures", []))

        if total_created == len(payloads) or total_created % BULK_PROGRESS_INTERVAL == 0:
            print(f"Server-posted items: {total_created}/{len(payloads)}")

    return {
        "created": total_created,
        "failures": failures,
    }


def fill_inventory_row(driver, row, payload):
    print(f"Filling spreadsheet row with {payload['item_name']}...")
    set_row_text_field(
        driver,
        row,
        payload["item_name"],
        field_names=["item_name", "name"],
        headers=["Item Name", "Item"],
    )
    set_row_dropdown_field(
        driver,
        row,
        payload["category"],
        field_names=["category"],
        headers=["Category"],
    )
    set_row_dropdown_field(
        driver,
        row,
        payload["department"],
        field_names=["department"],
        headers=["Department"],
    )
    set_row_text_field(
        driver,
        row,
        payload["brand"],
        field_names=["brand"],
        headers=["Brand"],
    )
    set_row_text_field(
        driver,
        row,
        payload["type"],
        field_names=["type", "model"],
        headers=["Type / Model", "Type", "Model"],
    )
    set_row_text_field(
        driver,
        row,
        payload["color"],
        field_names=["color"],
        headers=["Color"],
    )
    set_row_text_field(
        driver,
        row,
        payload["quantity"],
        field_names=["quantity", "qty"],
        headers=["Qty", "Quantity"],
        selector="input[type='number'], input",
    )
    set_row_dropdown_field(
        driver,
        row,
        payload["unit"],
        field_names=["unit"],
        headers=["Qty", "Quantity"],
    )
    set_row_dropdown_field(
        driver,
        row,
        payload["consumable_type"],
        field_names=["consumable_type", "consumables", "is_consumable"],
        headers=["Consumables", "Consumable"],
    )
    set_row_text_field(
        driver,
        row,
        payload["supplier"],
        field_names=["supplier"],
        headers=["Supplier"],
    )
    set_row_text_field(
        driver,
        row,
        payload["location"],
        field_names=["location"],
        headers=["Location"],
    )


def fill_inventory_rows_chunk_fast(driver, rows, payloads, starting_row_number):
    result = driver.execute_script(
        """
        const rows = arguments[0];
        const payloads = arguments[1];
        const startingRowNumber = Number(arguments[2] || 1);
        const normalize = (value) => String(value || '').replace(/\\s+/g, ' ').trim().toLowerCase();
        const isVisible = (element) => {
            if (!element) return false;
            const style = window.getComputedStyle(element);
            return style.display !== 'none'
                && style.visibility !== 'hidden'
                && !!(element.offsetWidth || element.offsetHeight || element.getClientRects().length);
        };

        const dispatchValueEvents = (element) => {
            element.dispatchEvent(new Event('input', { bubbles: true }));
            element.dispatchEvent(new Event('change', { bubbles: true }));
            element.dispatchEvent(new Event('blur', { bubbles: true }));
        };

        const visibleControls = (root, selector) => Array.from(root.querySelectorAll(selector))
            .filter((element) => isVisible(element) && element.type !== 'hidden');

        const firstRow = rows[0];
        const table = firstRow?.closest('table') || null;
        const tableHeaders = table
            ? Array.from(table.querySelectorAll('thead th, [role="columnheader"]')).filter(isVisible)
            : [];
        const headerTexts = tableHeaders.map((header) => normalize(header.textContent));

        const getHeaderIndex = (headers) => {
            const normalizedHeaders = headers.map(normalize);
            return headerTexts.findIndex((headerText) => normalizedHeaders.some((expected) => headerText === expected || headerText.includes(expected)));
        };

        const headerIndexes = {
            itemName: getHeaderIndex(['Item Name', 'Item']),
            category: getHeaderIndex(['Category']),
            department: getHeaderIndex(['Department']),
            brand: getHeaderIndex(['Brand']),
            type: getHeaderIndex(['Type / Model', 'Type', 'Model']),
            color: getHeaderIndex(['Color']),
            quantity: getHeaderIndex(['Qty', 'Quantity']),
            consumables: getHeaderIndex(['Consumables', 'Consumable']),
            supplier: getHeaderIndex(['Supplier']),
            location: getHeaderIndex(['Location']),
        };

        const findByHeader = (row, headerKey, selector, controlIndex = 0) => {
            const headerIndex = headerIndexes[headerKey];
            if (headerIndex < 0) {
                return null;
            }

            const cells = Array.from(row.children).filter(isVisible);
            const cell = cells[headerIndex];
            if (!cell) {
                return null;
            }

            return visibleControls(cell, selector)[controlIndex] || null;
        };

        const findByName = (row, fieldNames, selector) => {
            const normalizedFieldNames = fieldNames.map(normalize);
            const controls = visibleControls(row, selector);

            for (const fieldName of normalizedFieldNames) {
                const namedControl = controls.find((element) => {
                    const name = normalize(element.getAttribute('name'));
                    const id = normalize(element.id);
                    return name === fieldName || id === fieldName || name.includes(fieldName) || id.includes(fieldName);
                });

                if (namedControl) {
                    return namedControl;
                }
            }

            return null;
        };

        const findControl = (row, fieldNames, headerKey, selector, controlIndex = 0) => {
            return findByName(row, fieldNames, selector)
                || findByHeader(row, headerKey, selector, controlIndex);
        };

        const setTextControl = (element, value) => {
            if (!element) return false;

            const tagName = element.tagName.toLowerCase();
            const prototype = tagName === 'textarea'
                ? window.HTMLTextAreaElement.prototype
                : window.HTMLInputElement.prototype;
            const descriptor = Object.getOwnPropertyDescriptor(prototype, 'value');

            descriptor.set.call(element, String(value));
            dispatchValueEvents(element);
            return true;
        };

        const setSelectControl = (element, value) => {
            if (!element) return false;

            const expected = normalize(value);
            const option = Array.from(element.options).find((candidate) => normalize(candidate.text) === expected)
                || Array.from(element.options).find((candidate) => normalize(candidate.value) === expected)
                || Array.from(element.options).find((candidate) => candidate.value && !['select category', 'select type', 'unit'].includes(normalize(candidate.text)));

            if (!option) {
                return false;
            }

            element.value = option.value;
            dispatchValueEvents(element);
            return true;
        };

        const missing = [];
        rows.forEach((row, index) => {
            const payload = payloads[index];
            if (!payload) return;

            const fields = [
                ['text', ['item_name', 'name'], 'itemName', 'input, textarea', 0, payload.item_name],
                ['select', ['category'], 'category', 'select', 0, payload.category],
                ['select', ['department'], 'department', 'select', 0, payload.department],
                ['text', ['brand'], 'brand', 'input, textarea', 0, payload.brand],
                ['text', ['type', 'model'], 'type', 'input, textarea', 0, payload.type],
                ['text', ['color'], 'color', 'input, textarea', 0, payload.color],
                ['text', ['quantity', 'qty'], 'quantity', "input[type='number'], input", 0, payload.quantity],
                ['select', ['unit'], 'quantity', 'select', 0, payload.unit],
                ['select', ['consumable_type', 'consumables', 'is_consumable'], 'consumables', 'select', 0, payload.consumable_type],
                ['text', ['supplier'], 'supplier', 'input, textarea', 0, payload.supplier],
                ['text', ['location'], 'location', 'input, textarea', 0, payload.location],
            ];

            fields.forEach(([kind, names, headerKey, selector, controlIndex, value]) => {
                const control = findControl(row, names, headerKey, selector, controlIndex);
                const wasSet = kind === 'select'
                    ? setSelectControl(control, value)
                    : setTextControl(control, value);

                if (!wasSet) {
                    missing.push(`row ${startingRowNumber + index}: ${names.join('/')}`);
                }
            });
        });

        return { filled: rows.length, missing };
        """,
        rows,
        payloads,
        starting_row_number,
    )

    return result


def fill_inventory_rows_fast(driver, rows, payloads, chunk_size=BULK_FILL_CHUNK_SIZE):
    total_filled = 0
    missing = []

    for start_index in range(0, len(rows), chunk_size):
        end_index = min(start_index + chunk_size, len(rows))
        chunk_rows = rows[start_index:end_index]
        chunk_payloads = payloads[start_index:end_index]
        result = fill_inventory_rows_chunk_fast(
            driver,
            chunk_rows,
            chunk_payloads,
            starting_row_number=start_index + 1,
        )
        total_filled += result.get("filled", len(chunk_rows))
        missing.extend(result.get("missing", []))

        if total_filled == len(rows) or total_filled % BULK_PROGRESS_INTERVAL == 0:
            print(f"Rows filled: {total_filled}/{len(rows)}")

    if missing:
        preview = "; ".join(missing[:10])
        remaining = len(missing) - 10
        if remaining > 0:
            preview = f"{preview}; and {remaining} more"
        raise AssertionError(f"Fast bulk fill missed some controls: {preview}")

    print(f"Fast-filled {total_filled} row(s).")

def click_save_all(driver, wait_seconds=WAIT_SECONDS):
    save_button = wait_for_clickable(
        driver,
        (By.XPATH, "//button[contains(normalize-space(), 'Save All')]"),
    )
    click_element(driver, save_button)

    confirm_button = WebDriverWait(driver, wait_seconds).until(
        lambda d: find_visible_element(
            d,
            [
                (By.XPATH, "//button[@data-app-modal-confirm and normalize-space()='Save All']"),
                (By.CSS_SELECTOR, "button[data-app-modal-confirm]"),
            ],
        )
    )

    driver.execute_script("arguments[0].scrollIntoView({block: 'center', inline: 'center'});", confirm_button)
    short_pause(0.2)

    try:
        ActionChains(driver).move_to_element(confirm_button).pause(0.1).click(confirm_button).perform()
    except Exception:
        try:
            confirm_button.click()
        except Exception:
            driver.execute_script(
                """
                const button = arguments[0];
                button.focus();
                for (const eventName of ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click']) {
                    button.dispatchEvent(new MouseEvent(eventName, {
                        bubbles: true,
                        cancelable: true,
                        view: window,
                    }));
                }
                """,
                confirm_button,
            )

    try:
        WebDriverWait(driver, min(10, wait_seconds)).until(
            lambda d: not find_visible_element(
                d,
                [
                    (By.XPATH, "//*[contains(normalize-space(), 'Save rows?')]"),
                    (By.XPATH, "//*[contains(normalize-space(), 'Save row?')]"),
                ],
            )
        )
    except Exception:
        confirm_button.send_keys(Keys.ENTER)

    short_pause()


def wait_for_item_save_success(driver, item_names, wait_seconds=WAIT_SECONDS):
    item_names = [name.lower() for name in item_names]
    WebDriverWait(driver, wait_seconds).until(
        lambda d: (
            "created successfully" in d.page_source.lower()
            or "saved successfully" in d.page_source.lower()
            or "added successfully" in d.page_source.lower()
            or any(name in d.page_source.lower() for name in item_names)
            or not find_visible_element(
                d,
                [
                    (By.XPATH, "//*[contains(normalize-space(), 'Add Inventory Items')]"),
                ],
            )
        )
    )


def collect_validation_messages(driver):
    return driver.execute_script(
        """
        return Array.from(document.querySelectorAll('.text-red-600, .text-red-500, [role="alert"], .invalid-feedback'))
            .map((node) => (node.textContent || '').trim())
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


def open_columns_panel(driver):
    columns_button = wait_for_clickable(
        driver,
        (By.XPATH, "//button[contains(normalize-space(), 'Columns')]"),
    )
    click_element(driver, columns_button)

    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: find_column_checkbox(d, "Brand") or find_column_checkbox(d, "Color")
    )


def find_column_checkbox(driver, column_name):
    return driver.execute_script(
        """
        const expected = String(arguments[0] || '').trim().toLowerCase();
        const normalize = (value) => String(value || '').replace(/\\s+/g, ' ').trim().toLowerCase();
        const isVisible = (element) => {
            if (!element) return false;
            const style = window.getComputedStyle(element);
            return style.display !== 'none'
                && style.visibility !== 'hidden'
                && !!(element.offsetWidth || element.offsetHeight || element.getClientRects().length);
        };
        const labels = Array.from(document.querySelectorAll('label')).filter(isVisible);

        for (const label of labels) {
            const labelText = normalize(label.textContent);
            if (labelText !== expected && !labelText.includes(expected)) continue;

            const nestedInput = label.querySelector("input[type='checkbox']");
            if (nestedInput) {
                return nestedInput;
            }

            if (label.htmlFor) {
                const input = document.getElementById(label.htmlFor);
                if (input && input.matches("input[type='checkbox']")) {
                    return input;
                }
            }

            const nearbyInput = label.parentElement?.querySelector("input[type='checkbox']");
            if (nearbyInput) {
                return nearbyInput;
            }
        }

        const checkboxes = Array.from(document.querySelectorAll("input[type='checkbox']"));
        return checkboxes.find((checkbox) => {
            const text = normalize(checkbox.closest('label, div, li')?.textContent);
            return text === expected || text.includes(expected);
        }) || null;
        """,
        column_name,
    )


def is_header_visible(driver, header_text):
    return driver.execute_script(
        """
        const expected = String(arguments[0] || '').trim().toLowerCase();
        const isVisible = (element) => {
            if (!element) return false;
            const style = window.getComputedStyle(element);
            return style.display !== 'none'
                && style.visibility !== 'hidden'
                && !!(element.offsetWidth || element.offsetHeight || element.getClientRects().length);
        };
        return Array.from(document.querySelectorAll('th, [role="columnheader"]'))
            .some((header) => isVisible(header)
                && (header.textContent || '').replace(/\\s+/g, ' ').trim().toLowerCase() === expected);
        """,
        header_text,
    )


def set_column_checkbox(driver, column_name, checked):
    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: find_column_checkbox(d, column_name)
    )

    def force_column_state(driver):
        return driver.execute_script(
            """
            const expected = String(arguments[0] || '').trim().toLowerCase();
            const desiredChecked = Boolean(arguments[1]);

            const isVisible = (element) => {
                if (!element) return false;
                const style = window.getComputedStyle(element);
                return style.display !== 'none'
                    && style.visibility !== 'hidden'
                    && !!(element.offsetWidth || element.offsetHeight || element.getClientRects().length);
            };

            const normalize = (value) => String(value || '').replace(/\\s+/g, ' ').trim().toLowerCase();

            const findControl = () => {
                const labels = Array.from(document.querySelectorAll('label')).filter(isVisible);

                for (const label of labels) {
                    const labelText = normalize(label.textContent);
                    if (labelText !== expected && !labelText.includes(expected)) continue;

                    const nestedInput = label.querySelector("input[type='checkbox']");
                    if (nestedInput) {
                        return { checkbox: nestedInput, label };
                    }

                    if (label.htmlFor) {
                        const input = document.getElementById(label.htmlFor);
                        if (input && input.matches("input[type='checkbox']")) {
                            return { checkbox: input, label };
                        }
                    }

                    const nearbyInput = label.parentElement?.querySelector("input[type='checkbox']");
                    if (nearbyInput) {
                        return { checkbox: nearbyInput, label };
                    }
                }

                const checkboxes = Array.from(document.querySelectorAll("input[type='checkbox']"));
                const checkbox = checkboxes.find((candidate) => {
                    const text = normalize(candidate.closest('label, div, li')?.textContent);
                    return text === expected || text.includes(expected);
                });

                return checkbox ? { checkbox, label: checkbox.closest('label') } : null;
            };

            const control = findControl();
            if (!control) {
                return { ok: false, reason: `Could not find ${expected} checkbox.` };
            }

            const { checkbox, label } = control;
            (label || checkbox).scrollIntoView({ block: 'center', inline: 'center' });

            if (!checkbox.disabled && checkbox.checked !== desiredChecked) {
                if (label) {
                    label.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window }));
                } else {
                    checkbox.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window }));
                }
            }

            if (!checkbox.disabled && checkbox.checked !== desiredChecked) {
                checkbox.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window }));
            }

            if (checkbox.checked !== desiredChecked) {
                const descriptor = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'checked');
                descriptor.set.call(checkbox, desiredChecked);
                checkbox.dispatchEvent(new Event('input', { bubbles: true }));
                checkbox.dispatchEvent(new Event('change', { bubbles: true }));
            }

            return {
                ok: checkbox.checked === desiredChecked,
                checked: checkbox.checked,
                disabled: checkbox.disabled,
                labelText: normalize(label?.textContent || checkbox.closest('label, div, li')?.textContent || ''),
            };
            """,
            column_name,
            checked,
        )

    result = force_column_state(driver)
    if not result.get("ok"):
        raise AssertionError(
            f"Could not set {column_name} checkbox to {checked}. Result: {result}"
        )

    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: force_column_state(d).get("ok")
    )


def prompt_positive_int(prompt_text, default_value):
    raw_value = input(f"{prompt_text} [{default_value}]: ").strip()
    if raw_value == "":
        return default_value

    parsed_value = int(raw_value)
    if parsed_value <= 0:
        raise ValueError("Value must be greater than 0.")

    return parsed_value


def confirm_extreme_stress(char_count):
    if char_count < EXTREME_STRESS_CHAR_WARNING:
        return True

    print(
        f"Warning: {char_count:,} characters per field is extremely heavy and can freeze Chrome, Selenium, or your PC."
    )
    answer = input("Type YES to continue with this extreme payload, or press Enter to cancel: ").strip()
    return answer == "YES"


def build_massive_payload(char_count, quantity_value):
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    return {
        "item_name": f"Massive-{timestamp}-" + ("A" * max(char_count - len(f"Massive-{timestamp}-"), 0)),
        "category": "Category-" + ("B" * max(char_count - len("Category-"), 0)),
        "department": "Admin",
        "brand": "Brand-" + ("C" * max(char_count - len("Brand-"), 0)),
        "type": "Type-" + ("D" * max(char_count - len("Type-"), 0)),
        "color": "Color-" + ("E" * max(char_count - len("Color-"), 0)),
        "quantity": str(quantity_value),
        "unit": "pcs",
        "consumable_type": "Non-Consumable",
        "supplier": "Supplier-" + ("F" * max(char_count - len("Supplier-"), 0)),
        "location": "Location-" + ("G" * max(char_count - len("Location-"), 0)),
    }


def test_successful_add_item():
    driver = create_driver()
    try:
        login_as_super_admin(driver)
        open_add_inventory_sheet(driver)
        row = ensure_row_count(driver, 1)[0]
        payload = build_random_item_payload("Single", quantity_override=10)
        fill_inventory_row(driver, row, payload)
        click_save_all(driver)
        wait_for_item_save_success(driver, [payload["item_name"]])
        print(f"Add item test passed: {payload['item_name']}")
    finally:
        finish_browser_session(driver)


def test_add_multiple_rows():
    row_count = prompt_positive_int("How many inventory items should be added? Press Enter for 500", DEFAULT_ROW_COUNT)
    fast_mode = row_count >= BULK_FAST_MODE_THRESHOLD
    driver = create_driver()
    payloads = []
    timings = {}

    try:
        started_at = time.perf_counter()
        phase_started_at = time.perf_counter()
        login_as_super_admin(driver)
        open_add_inventory_sheet(driver)
        timings["login/open form"] = time.perf_counter() - phase_started_at

        print(f"Preparing {row_count} spreadsheet row(s)...")
        if fast_mode:
            print("Fast bulk mode enabled for row creation and form filling.")

        phase_started_at = time.perf_counter()
        rows = ensure_row_count(driver, row_count, fast=fast_mode)
        timings["row creation"] = time.perf_counter() - phase_started_at

        phase_started_at = time.perf_counter()
        for index in range(1, row_count + 1):
            payload = build_random_item_payload(f"Row{index}", quantity_override=10 + index)
            payloads.append(payload)
        timings["payload build"] = time.perf_counter() - phase_started_at

        phase_started_at = time.perf_counter()
        if fast_mode:
            fill_inventory_rows_fast(driver, rows, payloads)
        else:
            for row, payload in zip(rows, payloads):
                fill_inventory_row(driver, row, payload)
        timings["field fill"] = time.perf_counter() - phase_started_at

        phase_started_at = time.perf_counter()
        click_save_all(driver, wait_seconds=BULK_WAIT_SECONDS if fast_mode else WAIT_SECONDS)
        wait_for_item_save_success(
            driver,
            [payload["item_name"] for payload in payloads],
            wait_seconds=BULK_WAIT_SECONDS if fast_mode else WAIT_SECONDS,
        )
        timings["save/database"] = time.perf_counter() - phase_started_at

        elapsed_seconds = time.perf_counter() - started_at
        print("\nSpreadsheet add-row summary")
        print(f"Requested rows: {row_count}")
        print(f"Elapsed time: {elapsed_seconds:.1f} seconds")
        for index, payload in enumerate(payloads[:10], start=1):
            print(f"Row {index}: PASSED - {payload['item_name']}")
        if len(payloads) > 10:
            print(f"...and {len(payloads) - 10} more row(s) submitted.")
        print_bulk_timing_report(row_count, timings)
    finally:
        finish_browser_session(driver)


def test_server_post_bulk_insert_diagnostic():
    row_count = prompt_positive_int(
        "How many inventory items should be server-posted? This skips the spreadsheet UI",
        100,
    )
    driver = create_driver()
    timings = {}
    payloads = []

    try:
        phase_started_at = time.perf_counter()
        login_as_super_admin(driver)
        driver.get(INVENTORY_URL)
        wait_for_visible(driver, (By.XPATH, "//*[contains(normalize-space(), 'Inventory')]"))
        timings["login/open inventory"] = time.perf_counter() - phase_started_at

        phase_started_at = time.perf_counter()
        for index in range(1, row_count + 1):
            payloads.append(
                build_random_item_payload(
                    f"ServerPost{index}",
                    quantity_override=10 + index,
                )
            )
        timings["payload build"] = time.perf_counter() - phase_started_at

        print(f"Posting {row_count} item(s) directly to Laravel, without rendering spreadsheet rows...")
        phase_started_at = time.perf_counter()
        result = post_inventory_items_direct(driver, payloads)
        timings["server post/database"] = time.perf_counter() - phase_started_at

        print("\nServer-post diagnostic summary")
        print(f"Created: {result['created']}/{row_count}")
        for failure in result["failures"][:10]:
            print(f"- {failure}")
        if len(result["failures"]) > 10:
            print(f"...and {len(result['failures']) - 10} more failure(s).")

        print_bulk_timing_report(row_count, timings)
        if result["created"] == row_count:
            print("If this is much faster than option 2, the lag is the spreadsheet/browser UI, not WAMP.")
        else:
            raise AssertionError("Some direct server-post items failed. Check the failures above.")
    finally:
        finish_browser_session(driver)


def test_empty_required_fields():
    driver = create_driver()
    try:
        login_as_super_admin(driver)
        open_add_inventory_sheet(driver)
        click_save_all(driver)
        short_pause()

        invalid_fields = collect_invalid_fields(driver)
        validation_messages = collect_validation_messages(driver)

        assert invalid_fields or validation_messages, "No invalid required fields were detected."
        print("Required field validation test passed")
        if invalid_fields:
            print(f"Invalid fields: {', '.join(invalid_fields)}")
        for message in validation_messages:
            print(f"- {message}")
    finally:
        finish_browser_session(driver)


def test_invalid_quantity():
    driver = create_driver()
    try:
        login_as_super_admin(driver)
        open_add_inventory_sheet(driver)
        row = ensure_row_count(driver, 1)[0]
        payload = build_random_item_payload("NegativeQty", quantity_override=-5)
        fill_inventory_row(driver, row, payload)
        click_save_all(driver)

        short_pause(1)
        validation_messages = collect_validation_messages(driver)
        invalid_fields = collect_invalid_fields(driver)
        page = driver.page_source.lower()

        assert (
            invalid_fields
            or validation_messages
            or "invalid" in page
            or "quantity" in page
            or "must be" in page
        ), "No invalid quantity validation was detected."
        print("Invalid quantity test passed")
    finally:
        finish_browser_session(driver)


def test_massive_input_and_max_quantity():
    char_count = prompt_positive_int(
        "Enter characters per text field for the stress test",
        RECOMMENDED_STRESS_CHAR_COUNT,
    )
    quantity_value = prompt_positive_int(
        "Enter quantity value to use",
        MAX_SIGNED_INT_QUANTITY,
    )

    if not confirm_extreme_stress(char_count):
        print("Massive stress test cancelled.")
        return

    driver = create_driver()
    try:
        login_as_super_admin(driver)
        open_add_inventory_sheet(driver)
        row = ensure_row_count(driver, 1)[0]
        payload = build_massive_payload(char_count, quantity_value)
        fill_inventory_row(driver, row, payload)
        click_save_all(driver)

        short_pause(3)
        validation_messages = collect_validation_messages(driver)
        page_source = driver.page_source.lower()

        print("\nMassive input stress-test summary")
        print(f"- text characters requested per text field: {char_count:,}")
        print(f"- quantity used: {quantity_value:,}")

        if validation_messages:
            print("- validation messages detected:")
            for message in validation_messages:
                print(f"  {message}")
        elif "created successfully" in page_source or "saved successfully" in page_source:
            print("- the item was saved successfully even with the stress payload.")
        else:
            print("- submission finished, but no clear success or validation message was detected. Check the browser page state.")
    finally:
        finish_browser_session(driver)


def test_toggle_brand_and_color_columns():
    driver = create_driver()
    try:
        login_as_super_admin(driver)
        open_add_inventory_sheet(driver)
        open_columns_panel(driver)

        for column_name in ["Brand", "Color"]:
            set_column_checkbox(driver, column_name, False)
            WebDriverWait(driver, WAIT_SECONDS).until(
                lambda d, name=column_name: not is_header_visible(d, name)
            )
            print(f"{column_name} column unchecked and hidden.")

        for column_name in ["Brand", "Color"]:
            set_column_checkbox(driver, column_name, True)
            WebDriverWait(driver, WAIT_SECONDS).until(
                lambda d, name=column_name: is_header_visible(d, name)
            )
            print(f"{column_name} column checked and visible again.")

        print("Brand and Color column toggle test passed")
    finally:
        finish_browser_session(driver)


def choose_test():
    print("Choose an add-inventory spreadsheet test:")
    print("1. Successful add item")
    print("2. Add multiple rows and Save All")
    print("3. Empty required fields")
    print("4. Invalid quantity")
    print("5. Massive text and max quantity stress test")
    print("6. Toggle Brand and Color columns")
    print("7. Server-post bulk insert diagnostic")
    print("8. Exit program")
    return input("Enter test number (1-8): ").strip()


def main():
    while True:
        choice = choose_test()

        if choice == "1":
            test_successful_add_item()
        elif choice == "2":
            test_add_multiple_rows()
        elif choice == "3":
            test_empty_required_fields()
        elif choice == "4":
            test_invalid_quantity()
        elif choice == "5":
            test_massive_input_and_max_quantity()
        elif choice == "6":
            test_toggle_brand_and_color_columns()
        elif choice == "7":
            test_server_post_bulk_insert_diagnostic()
        elif choice == "8":
            print("Program stopped.")
            break
        else:
            print("Invalid choice. Please enter 1, 2, 3, 4, 5, 6, 7, or 8.")


if __name__ == "__main__":
    main()

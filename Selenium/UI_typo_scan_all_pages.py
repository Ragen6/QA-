import argparse
import json
import re
import sys
import time
import traceback
from collections import defaultdict
from datetime import datetime

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from symspellpy import SymSpell, Verbosity

LOGIN_URL = "http://127.0.0.1:8000/login"
HOME_URL = "http://127.0.0.1:8000/"
WAIT_SECONDS = 10
ACTION_DELAY_SECONDS = 0.4
PART_HIGHLIGHT_DELAY_SECONDS = 0.08
KEEP_BROWSER_OPEN = sys.stdout.isatty()
LOW_CONFIDENCE_MIN_OCCURRENCES = 2

LOGIN_EMAIL = "superadmin@example.com"
LOGIN_PASSWORD = "password123"

REPORT_PREFIX = "ui_typo_scan_report"

# Add app-specific terms here to reduce false positives.
CUSTOM_ALLOWLIST = {
    "inventrack",
    "pro",
    "inventory",
    "dashboard",
    "archive",
    "reports",
    "requests",
    "analytics",
    "settings",
    "logout",
    "scanner",
    "stock",
    "borrow",
    "signin",
    "login",
    "email",
    "password",
    "admin",
    "superadmin",
    "employee",
    "users",
    "management",
    "profile",
    "local",
    "dev",
    "qr",
    "sku",
    "pcs",
    "ream",
    "box",
    "pack",
    "set",
    "kg",
    "ui",
    "ims",
    "bob",
    "smith",
    "a4",
    "epson",
    "dell",
    "latitude",
    "it",
    "pdf",
    "auto-generated",
    "irf",
    "unarchive",
    "usb",
    "hub",
    "iso",
    "ryzen",
    "intel",
    "asus",
    "amd",
}


def create_driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    return webdriver.Chrome(options=options)


def short_pause():
    time.sleep(ACTION_DELAY_SECONDS)


def tiny_pause():
    time.sleep(PART_HIGHLIGHT_DELAY_SECONDS)


def finish_browser_session(driver):
    if KEEP_BROWSER_OPEN:
        try:
            input("Typo scan finished. Press Enter to close the browser...")
        except EOFError:
            print("Typo scan finished. Interactive input is unavailable, so the browser will close automatically.")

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


def wait_for_page_ready(driver):
    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: d.execute_script("return document.readyState") == "complete"
    )
    wait_for_visible(driver, [(By.TAG_NAME, "body")])
    short_pause()


def open_login_page(driver):
    driver.get(LOGIN_URL)
    wait_for_page_ready(driver)


def initialize_scan_overlay(driver):
    driver.execute_script(
        """
        const overlayId = 'qa-typo-scan-overlay';
        let overlay = document.getElementById(overlayId);

        if (!overlay) {
            overlay = document.createElement('div');
            overlay.id = overlayId;
            overlay.style.position = 'fixed';
            overlay.style.top = '14px';
            overlay.style.right = '14px';
            overlay.style.zIndex = '999999';
            overlay.style.width = '300px';
            overlay.style.maxWidth = 'calc(100vw - 28px)';
            overlay.style.padding = '14px 16px';
            overlay.style.borderRadius = '16px';
            overlay.style.background = 'rgba(15, 23, 42, 0.92)';
            overlay.style.color = '#f8fafc';
            overlay.style.boxShadow = '0 20px 45px rgba(0, 0, 0, 0.28)';
            overlay.style.backdropFilter = 'blur(8px)';
            overlay.style.fontFamily = 'Segoe UI, Arial, sans-serif';
            overlay.style.pointerEvents = 'none';
            overlay.style.border = '1px solid rgba(148, 163, 184, 0.25)';
            document.body.appendChild(overlay);
        }
        """,
    )


def update_scan_overlay(driver, state):
    driver.execute_script(
        """
        const state = arguments[0];
        const overlayId = 'qa-typo-scan-overlay';
        let overlay = document.getElementById(overlayId);

        if (!overlay) {
            return;
        }

        const typoWords = Array.isArray(state.typo_words) ? state.typo_words : [];
        const typoMarkup = typoWords.length
            ? typoWords.map((word) => `
                <span style="
                    display:inline-flex;
                    align-items:center;
                    padding:4px 8px;
                    border-radius:9999px;
                    background:rgba(239, 68, 68, 0.18);
                    color:#fecaca;
                    font-size:12px;
                    font-weight:700;
                    line-height:1.2;
                ">${word}</span>
            `).join('')
            : '<span style="font-size:12px;color:#94a3b8;">No typos detected on this page yet.</span>';

        overlay.innerHTML = `
            <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:10px;">
                <div style="font-size:13px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:#93c5fd;">
                    QA Typo Scan
                </div>
                <div style="font-size:12px;color:#cbd5e1;">
                    ${state.current_index}/${state.total_pages}
                </div>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:10px;">
                <div style="padding:10px;border-radius:12px;background:rgba(37, 99, 235, 0.18);">
                    <div style="font-size:11px;color:#bfdbfe;text-transform:uppercase;">Success</div>
                    <div style="font-size:22px;font-weight:800;line-height:1.1;">${state.success_count}</div>
                </div>
                <div style="padding:10px;border-radius:12px;background:rgba(249, 115, 22, 0.18);">
                    <div style="font-size:11px;color:#fed7aa;text-transform:uppercase;">Typos</div>
                    <div style="font-size:22px;font-weight:800;line-height:1.1;">${state.typo_count}</div>
                </div>
            </div>
            <div style="font-size:12px;color:#cbd5e1;margin-bottom:6px;">Current page</div>
            <div style="font-size:14px;font-weight:700;color:#f8fafc;word-break:break-word;">${state.current_page}</div>
            <div style="font-size:12px;color:#94a3b8;margin-top:8px;word-break:break-word;">${state.status}</div>
            <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:12px;">
                <div style="font-size:12px;color:#cbd5e1;">Part progress</div>
                <div style="font-size:12px;color:#f8fafc;">${state.current_part || 0}/${state.total_parts || 0}</div>
            </div>
            <div style="font-size:12px;color:#94a3b8;margin-top:6px;word-break:break-word;">${state.current_target || 'Waiting...'}</div>
            <div style="font-size:12px;color:#cbd5e1;margin-top:12px;margin-bottom:6px;">Detected typo words</div>
            <div style="display:flex;flex-wrap:wrap;gap:6px;max-height:120px;overflow:auto;">
                ${typoMarkup}
            </div>
        `;
        """,
        state,
    )


def login_for_typo_scan(driver):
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
    driver.get(HOME_URL)
    wait_for_page_ready(driver)


def get_sidebar_pages(driver):
    pages = driver.execute_script(
        """
        const links = Array.from(document.querySelectorAll('[data-sidebar-link], nav a[href]'));
        const visibleLinks = links.filter((link) => {
            const rect = link.getBoundingClientRect();
            const style = window.getComputedStyle(link);
            return rect.width > 0
                && rect.height > 0
                && style.visibility !== 'hidden'
                && style.display !== 'none'
                && link.href
                && !link.href.startsWith('javascript:')
                && !link.href.includes('#');
        });

        return visibleLinks.map((link) => ({
            label: (link.innerText || '').trim().replace(/\\s+/g, ' '),
            href: link.href,
        }));
        """
    )

    seen = set()
    unique_pages = []
    for page in pages:
        href = (page.get("href") or "").strip()
        label = (page.get("label") or href).strip()
        if not href or href in seen:
            continue
        seen.add(href)
        unique_pages.append({"label": label, "href": href})

    return unique_pages


def get_scannable_elements(driver):
    return driver.execute_script(
        """
        function normalizeText(value) {
            return String(value || '').replace(/\\s+/g, ' ').trim();
        }

        function ownText(element) {
            return normalizeText(
                Array.from(element.childNodes || [])
                    .filter((node) => node.nodeType === Node.TEXT_NODE)
                    .map((node) => node.textContent || '')
                    .join(' ')
            );
        }

        function pseudoText(element, pseudo) {
            const content = window.getComputedStyle(element, pseudo).content || '';
            if (!content || content === 'none' || content === 'normal') {
                return '';
            }
            return normalizeText(content.replace(/^["']|["']$/g, ''));
        }

        const semanticTextTags = new Set([
            'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
            'button', 'a', 'label', 'th', 'td', 'legend',
            'p', 'span', 'li', 'option', 'summary',
            'figcaption', 'dt', 'dd', 'small', 'strong', 'em'
        ]);

        const ignoredTags = new Set([
            'html', 'head', 'body', 'script', 'style', 'noscript',
            'svg', 'path', 'meta', 'link'
        ]);

        return Array.from(document.body.querySelectorAll('*')).filter((element) => {
            const tag = (element.tagName || '').toLowerCase();
            if (!tag || ignoredTags.has(tag)) {
                return false;
            }

            const rect = element.getBoundingClientRect();
            const style = window.getComputedStyle(element);
            if ((rect.width <= 0 && rect.height <= 0)
                || style.display === 'none'
                || style.visibility === 'hidden'
                || style.opacity === '0') {
                return false;
            }

            const visibleText = normalizeText(element.innerText);
            const directText = ownText(element);
            const placeholder = normalizeText(element.getAttribute('placeholder'));
            const ariaLabel = normalizeText(element.getAttribute('aria-label'));
            const ariaDescription = normalizeText(element.getAttribute('aria-description'));
            const ariaPlaceholder = normalizeText(element.getAttribute('aria-placeholder'));
            const title = normalizeText(element.getAttribute('title'));
            const alt = normalizeText(element.getAttribute('alt'));
            const value = normalizeText(
                ['input', 'textarea', 'button', 'option'].includes(tag)
                    ? (element.getAttribute('value') || '')
                    : ''
            );
            const beforeText = pseudoText(element, '::before');
            const afterText = pseudoText(element, '::after');
            const labelText = normalizeText(
                element.labels
                    ? Array.from(element.labels).map((label) => label.innerText || '').join(' ')
                    : ''
            );
            const selectText = normalizeText(
                tag === 'select' && element.options
                    ? Array.from(element.options).map((option) => option.textContent || '').join(' ')
                    : ''
            );

            return Boolean(
                directText
                || placeholder
                || ariaLabel
                || ariaDescription
                || ariaPlaceholder
                || title
                || alt
                || value
                || beforeText
                || afterText
                || labelText
                || selectText
                || (semanticTextTags.has(tag) && visibleText)
            );
        });
        """
    )


def highlight_scan_target(driver, element):
    driver.execute_script(
        """
        const current = arguments[0];
        const previous = window.__qaTypoLastHighlight;

        if (previous && previous.isConnected) {
            previous.style.outline = previous.dataset.qaPrevOutline || '';
            previous.style.boxShadow = previous.dataset.qaPrevBoxShadow || '';
            previous.style.backgroundColor = previous.dataset.qaPrevBackgroundColor || '';
        }

        if (!(current instanceof HTMLElement)) {
            window.__qaTypoLastHighlight = null;
            return;
        }

        current.dataset.qaPrevOutline = current.style.outline || '';
        current.dataset.qaPrevBoxShadow = current.style.boxShadow || '';
        current.dataset.qaPrevBackgroundColor = current.style.backgroundColor || '';
        current.style.outline = '3px solid #22c55e';
        current.style.boxShadow = '0 0 0 4px rgba(34, 197, 94, 0.22)';
        current.style.backgroundColor = 'rgba(34, 197, 94, 0.08)';
        current.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' });
        window.__qaTypoLastHighlight = current;
        """,
        element,
    )


def clear_highlighted_scan_target(driver):
    driver.execute_script(
        """
        const previous = window.__qaTypoLastHighlight;
        if (previous && previous.isConnected) {
            previous.style.outline = previous.dataset.qaPrevOutline || '';
            previous.style.boxShadow = previous.dataset.qaPrevBoxShadow || '';
            previous.style.backgroundColor = previous.dataset.qaPrevBackgroundColor || '';
        }
        window.__qaTypoLastHighlight = null;
        """
    )


def extract_text_entries_from_element(driver, element):
    return driver.execute_script(
        """
        const element = arguments[0];

        function normalizeText(value) {
            return String(value || '').replace(/\\s+/g, ' ').trim();
        }

        function ownText(element) {
            return normalizeText(
                Array.from(element.childNodes || [])
                    .filter((node) => node.nodeType === Node.TEXT_NODE)
                    .map((node) => node.textContent || '')
                    .join(' ')
            );
        }

        function pseudoText(element, pseudo) {
            const content = window.getComputedStyle(element, pseudo).content || '';
            if (!content || content === 'none' || content === 'normal') {
                return '';
            }
            return normalizeText(content.replace(/^["']|["']$/g, ''));
        }

        if (!(element instanceof HTMLElement)) {
            return { target: '', texts: [] };
        }

        const tag = element.tagName.toLowerCase();
        const texts = [];
        const push = (text, source) => {
            const normalized = normalizeText(text);
            if (normalized) {
                texts.push({ source, text: normalized });
            }
        };

        const semanticTextTags = new Set([
            'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
            'button', 'a', 'label', 'th', 'td', 'legend',
            'p', 'span', 'li', 'option', 'summary',
            'figcaption', 'dt', 'dd', 'small', 'strong', 'em'
        ]);

        const directText = ownText(element);
        const visibleText = normalizeText(element.innerText);

        if (semanticTextTags.has(tag) && visibleText) {
            push(visibleText, tag);
        } else if (directText) {
            push(directText, `${tag}-own-text`);
        }

        if (element.hasAttribute('placeholder')) {
            push(element.getAttribute('placeholder'), 'placeholder');
        }

        if (element.hasAttribute('aria-label')) {
            push(element.getAttribute('aria-label'), 'aria-label');
        }

        if (element.hasAttribute('aria-description')) {
            push(element.getAttribute('aria-description'), 'aria-description');
        }

        if (element.hasAttribute('aria-placeholder')) {
            push(element.getAttribute('aria-placeholder'), 'aria-placeholder');
        }

        if (element.hasAttribute('title')) {
            push(element.getAttribute('title'), 'title-attr');
        }

        if (element.hasAttribute('alt')) {
            push(element.getAttribute('alt'), 'alt');
        }

        if (['input', 'textarea', 'button', 'option'].includes(tag) && element.hasAttribute('value')) {
            push(element.getAttribute('value'), 'value-attr');
        }

        if (element.labels && element.labels.length) {
            Array.from(element.labels).forEach((label, index) => {
                push(label.innerText, `label-text-${index + 1}`);
            });
        }

        if (tag === 'select' && element.options) {
            Array.from(element.options).forEach((option, index) => {
                push(option.textContent, `select-option-${index + 1}`);
            });
        }

        push(pseudoText(element, '::before'), 'pseudo-before');
        push(pseudoText(element, '::after'), 'pseudo-after');

        const firstText = texts.length ? texts[0].text : '';
        return {
            target: `${tag}: ${firstText}`.trim(),
            texts,
        };
        """,
        element,
    )


def collect_ui_text_blocks_with_progress(driver, page_label, page_index, total_pages, success_count, typo_count):
    seen = set()
    blocks = []

    title = driver.title.strip()
    if title:
        seen.add(f"title|{title}")
        blocks.append({"source": "title", "text": title})

    elements = get_scannable_elements(driver)

    for part_index, element in enumerate(elements, start=1):
        try:
            highlight_scan_target(driver, element)
            entry = extract_text_entries_from_element(driver, element)
            update_scan_overlay(
                driver,
                {
                    "current_index": page_index,
                    "total_pages": total_pages,
                    "success_count": success_count,
                    "typo_count": typo_count,
                    "current_page": page_label,
                    "status": "Scanning visible UI text...",
                    "typo_words": [],
                    "current_part": part_index,
                    "total_parts": len(elements),
                    "current_target": entry.get("target") or "Scanning UI part...",
                },
            )

            for text_entry in entry.get("texts", []):
                key = f"{text_entry['source']}|{text_entry['text']}"
                if key in seen:
                    continue
                seen.add(key)
                blocks.append(text_entry)

            tiny_pause()
        except Exception:
            continue

    clear_highlighted_scan_target(driver)
    return blocks, len(elements)


def build_symspell():
    sym_spell = SymSpell(max_dictionary_edit_distance=2, prefix_length=7)

    frequency_dictionary_path = (
        ".venv\\Lib\\site-packages\\symspellpy\\frequency_dictionary_en_82_765.txt"
    )
    if not sym_spell.load_dictionary(frequency_dictionary_path, term_index=0, count_index=1):
        raise RuntimeError("Unable to load the SymSpell English frequency dictionary.")

    for word in CUSTOM_ALLOWLIST:
        sym_spell.create_dictionary_entry(word, 1_000_000)

    return sym_spell


def tokenize_text(text):
    return re.findall(r"[A-Za-z][A-Za-z'-]{2,}", text)


def normalize_token_variants(token):
    base_token = token.strip("-'").lower()
    variants = []

    if base_token:
        variants.append(base_token)

    if "-" in base_token:
        variants.extend(part for part in base_token.split("-") if part)

    return variants


def should_ignore_token(token):
    stripped = token.strip("-'").lower()

    if len(stripped) < 3:
        return True

    if any(char.isdigit() for char in stripped):
        return True

    if len(set(stripped)) == 1:
        return True

    if stripped in CUSTOM_ALLOWLIST:
        return True

    return False


def analyze_page_for_typos(page_name, page_url, blocks, sym_spell):
    token_contexts = defaultdict(list)

    for block in blocks:
        text = block["text"]
        for token in tokenize_text(text):
            for normalized in normalize_token_variants(token):
                if should_ignore_token(normalized):
                    continue
                token_contexts[normalized].append(text)

    findings = []

    for word in sorted(token_contexts.keys()):
        if word in CUSTOM_ALLOWLIST or word in sym_spell.words:
            continue

        suggestions = sym_spell.lookup(
            word,
            Verbosity.CLOSEST,
            max_edit_distance=2,
            include_unknown=False,
        )

        if not suggestions:
            continue

        suggestion = suggestions[0].term if suggestions else ""
        suggestion_distance = suggestions[0].distance if suggestions else None
        candidates = [item.term for item in suggestions[:5]]

        if suggestion_distance == 2 and len(token_contexts[word]) < LOW_CONFIDENCE_MIN_OCCURRENCES:
            continue

        findings.append(
            {
                "word": word,
                "count": len(token_contexts[word]),
                "suggestion": suggestion if suggestion != word else "",
                "suggestion_distance": suggestion_distance,
                "confidence": "high" if suggestion_distance in (None, 0, 1) else "low",
                "candidates": candidates,
                "contexts": token_contexts[word][:3],
                "page": page_name,
                "url": page_url,
            }
        )

    return findings


def scan_sidebar_pages_for_typos(driver):
    sym_spell = build_symspell()
    sidebar_pages = get_sidebar_pages(driver)
    if not sidebar_pages:
        raise RuntimeError("No sidebar pages were found for scanning.")

    page_reports = []
    success_count = 0
    typo_count = 0

    for index, page in enumerate(sidebar_pages, start=1):
        label = page["label"]
        href = page["href"]
        print(f"[{index}/{len(sidebar_pages)}] Scanning {label} -> {href}")
        try:
            driver.get(href)
            wait_for_page_ready(driver)
            initialize_scan_overlay(driver)
            update_scan_overlay(
                driver,
                {
                    "current_index": index,
                    "total_pages": len(sidebar_pages),
                    "success_count": success_count,
                    "typo_count": typo_count,
                    "current_page": label,
                    "status": "Scanning visible UI text...",
                    "typo_words": [],
                },
            )

            blocks, total_parts = collect_ui_text_blocks_with_progress(
                driver,
                label,
                index,
                len(sidebar_pages),
                success_count,
                typo_count,
            )
            findings = analyze_page_for_typos(label, href, blocks, sym_spell)
            success_count += 1
            typo_count += len(findings)

            update_scan_overlay(
                driver,
                {
                    "current_index": index,
                    "total_pages": len(sidebar_pages),
                    "success_count": success_count,
                    "typo_count": typo_count,
                    "current_page": label,
                    "status": f"Done. Found {len(findings)} possible typo(s) on this page.",
                    "typo_words": [finding["word"] for finding in findings[:12]],
                    "current_part": total_parts,
                    "total_parts": total_parts,
                    "current_target": "Page scan complete",
                },
            )
            short_pause()

            page_reports.append(
                {
                    "page": label,
                    "url": href,
                    "texts_scanned": len(blocks),
                    "success": True,
                    "typo_count": len(findings),
                    "typo_findings": findings,
                    "error": "",
                }
            )
            print(f"    -> {len(findings)} possible typo(s) found across {len(blocks)} text block(s)")
        except Exception as error:
            clear_highlighted_scan_target(driver)
            update_scan_overlay(
                driver,
                {
                    "current_index": index,
                    "total_pages": len(sidebar_pages),
                    "success_count": success_count,
                    "typo_count": typo_count,
                    "current_page": label,
                    "status": f"Page scan failed: {error}",
                    "typo_words": [],
                    "current_part": 0,
                    "total_parts": 0,
                    "current_target": href,
                },
            )
            page_reports.append(
                {
                    "page": label,
                    "url": href,
                    "texts_scanned": 0,
                    "success": False,
                    "typo_count": 0,
                    "typo_findings": [],
                    "error": str(error),
                }
            )
            print(f"    -> scan failed: {error}")

    counters = {
        "success_count": success_count,
        "typo_count": typo_count,
    }

    return page_reports, counters


def build_summary(page_reports, counters):
    word_index = defaultdict(list)

    for report in page_reports:
        for finding in report["typo_findings"]:
            word_index[finding["word"]].append(
                {
                    "page": finding["page"],
                    "url": finding["url"],
                    "suggestion": finding["suggestion"],
                    "count": finding["count"],
                    "contexts": finding["contexts"],
                }
            )

    return {
        "pages_scanned": len(page_reports),
        "success_count": counters["success_count"],
        "typo_count": counters["typo_count"],
        "unique_suspicious_words": len(word_index),
        "failed_pages": [
            {
                "page": report["page"],
                "url": report["url"],
                "error": report.get("error", ""),
            }
            for report in page_reports
            if not report["success"]
        ],
        "word_index": dict(sorted(word_index.items())),
    }


def write_text_report(page_reports, counters, timestamp=None):
    timestamp = timestamp or datetime.now().strftime("%Y%m%d_%H%M%S")
    txt_path = f"{REPORT_PREFIX}_{timestamp}.txt"

    summary = build_summary(page_reports, counters)

    with open(txt_path, "w", encoding="utf-8") as txt_file:
        txt_file.write("UI Typo Scan Report\n")
        txt_file.write(f"Generated at: {timestamp}\n")
        txt_file.write(f"Pages scanned: {summary['pages_scanned']}\n")
        txt_file.write(f"Successful page scans: {summary['success_count']}\n")
        txt_file.write(f"Typo count: {summary['typo_count']}\n")
        txt_file.write(f"Unique suspicious words: {summary['unique_suspicious_words']}\n\n")

        if summary["word_index"]:
            txt_file.write("Unique suspicious words summary\n")
            txt_file.write("--------------------------------\n")
            for word, entries in summary["word_index"].items():
                page_list = ", ".join(sorted({entry["page"] for entry in entries}))
                suggestion = next((entry["suggestion"] for entry in entries if entry["suggestion"]), "")
                txt_file.write(f"- {word}")
                if suggestion:
                    txt_file.write(f" -> suggestion: {suggestion}")
                txt_file.write(f" | pages: {page_list}\n")
            txt_file.write("\n")

        if summary["failed_pages"]:
            txt_file.write("Failed pages\n")
            txt_file.write("------------\n")
            for failed_page in summary["failed_pages"]:
                txt_file.write(f"- {failed_page['page']} ({failed_page['url']}): {failed_page['error']}\n")
            txt_file.write("\n")

        if summary["typo_count"] == 0:
            txt_file.write("No likely typos were found.\n")
        else:
            for report in page_reports:
                txt_file.write(f"Page: {report['page']}\n")
                txt_file.write(f"URL: {report['url']}\n")
                txt_file.write(f"Texts scanned: {report['texts_scanned']}\n")
                txt_file.write(f"Scan success: {report['success']}\n")
                txt_file.write(f"Page typo count: {report['typo_count']}\n")
                if report.get("error"):
                    txt_file.write(f"Error: {report['error']}\n")

                if not report["typo_findings"]:
                    txt_file.write("Likely typos: none\n\n")
                    continue

                txt_file.write("Likely typos:\n")
                for finding in report["typo_findings"]:
                    txt_file.write(f"- {finding['word']}")
                    if finding["suggestion"]:
                        txt_file.write(f" -> suggestion: {finding['suggestion']}")
                    if finding.get("confidence"):
                        txt_file.write(f" [{finding['confidence']} confidence]")
                    txt_file.write(f" (count: {finding['count']})\n")
                    for context in finding["contexts"]:
                        txt_file.write(f"  context: {context}\n")
                txt_file.write("\n")

        txt_file.write("Suggestion:\n")
        txt_file.write("- Review the flagged words manually before changing UI text.\n")
        txt_file.write("- Add valid app-specific words into CUSTOM_ALLOWLIST to reduce false positives next run.\n")

    return txt_path, summary


def write_json_report(page_reports, counters, timestamp=None):
    timestamp = timestamp or datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = f"{REPORT_PREFIX}_{timestamp}.json"
    summary = build_summary(page_reports, counters)

    with open(json_path, "w", encoding="utf-8") as json_file:
        json.dump(
            {
                "generated_at": timestamp,
                "summary": summary,
                "page_reports": page_reports,
            },
            json_file,
            indent=2,
        )

    return json_path, summary


def parse_args():
    parser = argparse.ArgumentParser(description="Scan visible UI text across sidebar pages for possible typos.")
    parser.add_argument("--login-url", default=LOGIN_URL, help="Login page URL")
    parser.add_argument("--home-url", default=HOME_URL, help="Home page URL after login")
    parser.add_argument("--login-email", default=LOGIN_EMAIL, help="Login email")
    parser.add_argument("--login-password", default=LOGIN_PASSWORD, help="Login password")
    parser.add_argument(
        "--keep-browser-open",
        action="store_true",
        help="Keep the browser open after the scan finishes",
    )
    parser.add_argument(
        "--close-browser",
        action="store_true",
        help="Force the browser to close after the scan finishes",
    )
    return parser.parse_args()


def apply_runtime_config(args):
    global LOGIN_URL, HOME_URL, LOGIN_EMAIL, LOGIN_PASSWORD, KEEP_BROWSER_OPEN

    LOGIN_URL = args.login_url
    HOME_URL = args.home_url
    LOGIN_EMAIL = args.login_email
    LOGIN_PASSWORD = args.login_password

    if args.close_browser:
        KEEP_BROWSER_OPEN = False
    elif args.keep_browser_open:
        KEEP_BROWSER_OPEN = True


def main():
    args = parse_args()
    apply_runtime_config(args)

    driver = create_driver()
    try:
        login_for_typo_scan(driver)
        initialize_scan_overlay(driver)
        update_scan_overlay(
            driver,
            {
                "current_index": 0,
                "total_pages": 0,
                "success_count": 0,
                "typo_count": 0,
                "current_page": "Preparing scan",
                "status": "Collecting sidebar pages...",
                "typo_words": [],
            },
        )
        page_reports, counters = scan_sidebar_pages_for_typos(driver)
        report_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        txt_path, summary = write_text_report(page_reports, counters, timestamp=report_timestamp)
        json_path, _ = write_json_report(page_reports, counters, timestamp=report_timestamp)
        update_scan_overlay(
            driver,
            {
                "current_index": summary["pages_scanned"],
                "total_pages": summary["pages_scanned"],
                "success_count": summary["success_count"],
                "typo_count": summary["typo_count"],
                "current_page": "Scan complete",
                "status": f"Reports saved to {txt_path} and {json_path}",
                "typo_words": [],
            },
        )

        print("\nTypo scan completed.")
        print(f"Pages scanned: {summary['pages_scanned']}")
        print(f"Successful page scans: {summary['success_count']}")
        print(f"Typo count: {summary['typo_count']}")
        print(f"Unique suspicious words: {summary['unique_suspicious_words']}")
        print(f"Text report: {txt_path}")
        print(f"JSON report: {json_path}")
    except Exception:
        traceback.print_exc()
    finally:
        finish_browser_session(driver)


if __name__ == "__main__":
    main()

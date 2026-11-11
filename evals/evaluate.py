# evaluate.py
# Job of this file: score how well the AI steps work.
# It runs ONLY the understand and extract_entries steps on every message in
# test_messages.py, compares the results with what we expect, and prints
# the accuracy per category plus every failure.
# It never touches the database: the shop prices come from the starter catalogue, and the
# fake EVAL_SHOP_ID below only fills the shop_id that every step expects (nothing reads it).
#
# Run:  python -m evals.evaluate

import logging
import sys
import time
from collections import defaultdict

from app import nodes
from app.database import STARTER_CATALOGUE
from app.llm import is_rate_limit_error
from app.nodes import extract_entries, understand
from app.whatsapp import normalize_phone
from evals.test_messages import TEST_MESSAGES



def starter_products() -> list[dict]:
    """
    The starter shop catalogue as a product list. The evals use this instead of the
    real products table, so the amounts they expect do not change when the shopkeeper
    edits prices (and the evals never need the database).
    """
    return [
        {"name": name, "price": price, "unit": unit, "category_name": category, "is_available": True}
        for category, _emoji, items in STARTER_CATALOGUE
        for name, price, unit in items
    ]


EVAL_SHOP_ID = 0  # not a real shop; load_shop_products is replaced below, so no row is ever read
nodes.load_shop_products = lambda shop_id: starter_products()

PAUSE_BETWEEN_CASES_SECONDS = 6   # about 2 model calls per case, so roughly 20 per minute at worst
WAIT_ON_LIMIT_SECONDS = 35        # Gemini tells us to retry after about 30 seconds
RETRIES = 4


def entry_key(customer: str, entry_type: str, amount: int | None) -> tuple:
    """Turns an entry into something we can compare: name in lower case, type, amount."""
    return (customer.strip().lower(), entry_type, amount)


def entries_match(expected: list[dict], actual: list[dict]) -> bool:
    """
    True if the actual entries are exactly the expected ones (any order).
    A phone number is compared only when the test expects one.
    """
    expected_keys = sorted(entry_key(e["customer"], e["type"], e["amount"]) for e in expected)
    actual_keys = sorted(entry_key(a["customer_name"], a["type"], a["amount"]) for a in actual)
    if expected_keys != actual_keys:
        return False
    for want in expected:
        if "phone" in want:
            found = [a for a in actual if a["customer_name"].lower() == want["customer"].lower()]
            if not found or normalize_phone(found[0].get("phone")) != normalize_phone(want["phone"]):
                return False
    return True


def run_case(case: dict) -> tuple[bool, str]:
    """Runs one test message. Returns (passed, explanation of what went wrong)."""
    state = {"shop_id": EVAL_SHOP_ID, "user_message": case["message"]}
    intent = understand(state)["intent"]
    if intent != case["intent"]:
        return False, f"intent: expected {case['intent']}, got {intent}"
    if case["intent"] != "add_entry":
        return True, ""
    actual = extract_entries(state)["entries"]
    if not entries_match(case["entries"], actual):
        got = [(a["customer_name"], a["type"], a["amount"]) for a in actual]
        want = [(e["customer"], e["type"], e["amount"]) for e in case["entries"]]
        return False, f"entries: expected {want}, got {got}"
    return True, ""


def run_case_with_retry(case: dict) -> tuple[bool, str]:
    """
    Runs one case. The free Gemini plan allows about 15 requests a minute,
    so on a rate limit error we wait and try again a few times.
    """
    for attempt in range(1, RETRIES + 1):
        try:
            return run_case(case)
        except Exception as error:  # noqa: BLE001 - one bad call must not stop the whole run
            if is_rate_limit_error(error) and attempt < RETRIES:
                print(f"      rate limit reached, waiting {WAIT_ON_LIMIT_SECONDS}s (try {attempt}/{RETRIES})")
                time.sleep(WAIT_ON_LIMIT_SECONDS)
                continue
            return False, f"error: {type(error).__name__}: {str(error)[:200]}"
    return False, "error: gave up after retries"


def main() -> None:
    """Runs every case, then prints accuracy per category and all failures."""
    sys.stdout.reconfigure(encoding="utf-8")  # some test messages are in Hindi script
    logging.basicConfig(level=logging.ERROR)
    passed_by_category: dict[str, list[bool]] = defaultdict(list)
    failures = []

    for number, case in enumerate(TEST_MESSAGES, 1):
        passed, reason = run_case_with_retry(case)
        time.sleep(PAUSE_BETWEEN_CASES_SECONDS)  # stay under the requests per minute limit
        passed_by_category[case["category"]].append(passed)
        print(f"[{number:02d}/{len(TEST_MESSAGES)}] {'PASS' if passed else 'FAIL'}  {case['message']}")
        if not passed:
            failures.append((case["message"], reason))

    print("\nAccuracy per category")
    for category, results in passed_by_category.items():
        print(f"  {category:<18} {sum(results)}/{len(results)}  ({100 * sum(results) / len(results):.0f}%)")
    total = [ok for results in passed_by_category.values() for ok in results]
    print(f"\nOverall: {sum(total)}/{len(total)}  ({100 * sum(total) / len(total):.0f}%)")

    if failures:
        print("\nFailures")
        for message, reason in failures:
            print(f"  - {message}\n      {reason}")


if __name__ == "__main__":
    main()

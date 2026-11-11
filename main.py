# main.py
# Job of this file: chat with HisaabKitaab in the terminal.
# It uses the same graph as the website, with one thread_id for the whole
# chat, and asks y/n for every reminder that needs approval.
#
# Run:  python main.py              (continues the chat called "terminal" of shop sharma-kirana)
#       python main.py --shop my-shop-id   (chat for another shop, by its Shop ID)
#       python main.py --thread abc (use another chat)
#       python main.py --lang hi    (replies in Hindi; en = English, mr = Marathi)

import argparse
import logging
import sys

from app import database as db
from app import service
from app.formatting import format_rupees
from app.i18n import LANGUAGES
from app.tracing import flush_tracing

EXIT_WORDS = {"exit", "quit", "q", "bye"}


def print_result(result: dict) -> None:
    """Shows the reply and any wa.me links from a finished run."""
    print(f"\nHisaabKitaab: {result['reply']}\n")
    for item in result["sent_results"]:
        if item["link"]:
            print(f"  WhatsApp link for {item['customer_name']}:\n  {item['link']}\n")


def ask_approvals(approval: dict) -> list[dict]:
    """Shows every drafted reminder and asks the shopkeeper y/n for each one."""
    decisions = []
    for reminder in approval["reminders"]:
        print(f"\n--- {reminder['customer_name']} owes {format_rupees(reminder['amount'])} ---")
        print(reminder["message"])
        answer = input("Send this reminder? (y/n): ").strip().lower()
        decisions.append({"reminder_id": reminder["reminder_id"], "approved": answer in {"y", "yes", "haan", "ha"}})
    return decisions


def handle_result(shop_id: int, result: dict, thread_id: str, language: str) -> None:
    """Prints the result. If reminders wait for approval, asks and resumes."""
    print_result(result)
    if result["approval"]:
        decisions = ask_approvals(result["approval"])
        print_result(service.resume(shop_id, thread_id, decisions, language))


def main() -> None:
    """Runs the chat loop until the user types exit."""
    parser = argparse.ArgumentParser(description="HisaabKitaab terminal chat")
    parser.add_argument("--shop", default="sharma-kirana", help="the Shop ID to work for (default: sharma-kirana)")
    parser.add_argument("--thread", default="terminal", help="conversation id (default: terminal)")
    parser.add_argument("--lang", default="en", choices=LANGUAGES, help="reply language: en, hi or mr")
    args = parser.parse_args()
    thread_id, language = args.thread, args.lang

    logging.basicConfig(level=logging.WARNING)
    db.init_db()
    shop = db.get_shop_by_slug(args.shop)
    if shop is None:
        print(f"There is no shop with the Shop ID '{args.shop}'.")
        sys.exit(1)
    shop_id = shop["id"]
    service.get_graph()

    print("HisaabKitaab: type your udhaar notes or ask a question. (type exit to quit)")
    # If the last session stopped while waiting for approval, continue it first
    waiting = service.pending_approval(shop_id, thread_id)
    if waiting:
        print("\nPichle reminders abhi approval ka intezaar kar rahe hain.")
        handle_result(shop_id, {"reply": "", "approval": waiting, "sent_results": []}, thread_id, language)

    try:
        while True:
            message = input("You: ").strip()
            if message.lower() in EXIT_WORDS:
                break
            if message:
                handle_result(shop_id, service.chat(shop_id, message, thread_id, language), thread_id, language)
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        flush_tracing()
        service.close_graph()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

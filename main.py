# main.py
# Job of this file: chat with HisaabKitaab in the terminal.
# It uses the same graph as the website, with one thread_id for the whole
# chat, and asks y/n for every reminder that needs approval.
#
# Run:  python main.py              (continues the chat called "terminal")
#       python main.py --thread abc (use another chat)

import argparse
import logging
import sys

from app import database as db
from app import service
from app.formatting import format_rupees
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


def handle_result(result: dict, thread_id: str) -> None:
    """Prints the result. If reminders wait for approval, asks and resumes."""
    print_result(result)
    if result["approval"]:
        decisions = ask_approvals(result["approval"])
        print_result(service.resume(thread_id, decisions))


def main() -> None:
    """Runs the chat loop until the user types exit."""
    parser = argparse.ArgumentParser(description="HisaabKitaab terminal chat")
    parser.add_argument("--thread", default="terminal", help="conversation id (default: terminal)")
    thread_id = parser.parse_args().thread

    logging.basicConfig(level=logging.WARNING)
    db.init_db()
    service.get_graph()

    print("HisaabKitaab: apna udhaar likhiye ya sawaal poochiye. (exit likh kar band karein)")
    # If the last session stopped while waiting for approval, continue it first
    waiting = service.pending_approval(thread_id)
    if waiting:
        print("\nPichle reminders abhi approval ka intezaar kar rahe hain.")
        handle_result({"reply": "", "approval": waiting, "sent_results": []}, thread_id)

    try:
        while True:
            message = input("You: ").strip()
            if message.lower() in EXIT_WORDS:
                break
            if message:
                handle_result(service.chat(message, thread_id), thread_id)
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        flush_tracing()
        service.close_graph()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

# test_messages.py
# Job of this file: 25 realistic, messy Hinglish messages with what we
# EXPECT the app to understand. evaluate.py runs them and scores the result.
#
# Each case has:
#   category : the group used for the accuracy report
#   message  : what the shopkeeper types
#   intent   : the expected intent
#   entries  : the expected entries (only for add_entry). "amount": None means
#              the amount must stay unknown, so the app asks a question.
#              Amounts from the price list: dal 140/kg, oil 160/litre, rice 60/kg,
#              sugar 45/kg, atta 45/kg, soap 40, biscuit 10/packet, maggi 14/packet,
#              milk 60/litre, eggs 8 each.

TEST_MESSAGES: list[dict] = [
    # ---------- add_credit: one credit, amount said or taken from the price list ----------
    {"category": "add_credit", "message": "Sharma ji ko 2 kg dal udhaar", "intent": "add_entry",
     "entries": [{"customer": "Sharma", "type": "credit", "amount": 280}]},
    {"category": "add_credit", "message": "Gupta ji ne 1 litre tel aur 5 kg chawal udhaar liya", "intent": "add_entry",
     "entries": [{"customer": "Gupta", "type": "credit", "amount": 460}]},
    {"category": "add_credit", "message": "Mehta ko 350 ka saman udhaar diya", "intent": "add_entry",
     "entries": [{"customer": "Mehta", "type": "credit", "amount": 350}]},
    {"category": "add_credit", "message": "Naya customer Rohan, number 9123456780, 1 kg atta udhaar", "intent": "add_entry",
     "entries": [{"customer": "Rohan", "type": "credit", "amount": 45, "phone": "9123456780"}]},

    # ---------- multiple_entries: several people in one message ----------
    {"category": "multiple_entries", "message": "Sharma ne 500 diye aur Gupta ko 3 packet biscuit udhaar", "intent": "add_entry",
     "entries": [{"customer": "Sharma", "type": "payment", "amount": 500},
                 {"customer": "Gupta", "type": "credit", "amount": 30}]},
    {"category": "multiple_entries", "message": "Verma ko 1 kg cheeni udhaar, Khan ne 200 de diye, Joshi ko 2 dozen ande udhaar", "intent": "add_entry",
     "entries": [{"customer": "Verma", "type": "credit", "amount": 45},
                 {"customer": "Khan", "type": "payment", "amount": 200},
                 {"customer": "Joshi", "type": "credit", "amount": 192}]},
    {"category": "multiple_entries", "message": "Anita aunty ko 800 ka saman udhaar aur Pooja ko 450 ka", "intent": "add_entry",
     "entries": [{"customer": "Anita", "type": "credit", "amount": 800},
                 {"customer": "Pooja", "type": "credit", "amount": 450}]},

    # ---------- payment ----------
    {"category": "payment", "message": "Gupta ne 500 diye", "intent": "add_entry",
     "entries": [{"customer": "Gupta", "type": "payment", "amount": 500}]},
    {"category": "payment", "message": "Sunita ji ne aaj 1500 jama kiye", "intent": "add_entry",
     "entries": [{"customer": "Sunita", "type": "payment", "amount": 1500}]},
    {"category": "payment", "message": "Rajesh ne poora hisaab chuka diya, 2200 rupaye", "intent": "add_entry",
     "entries": [{"customer": "Rajesh", "type": "payment", "amount": 2200}]},

    # ---------- missing_amount: the app must NOT guess, it must ask ----------
    {"category": "missing_amount", "message": "Mohan ko dal aur namak udhaar", "intent": "add_entry",
     "entries": [{"customer": "Mohan", "type": "credit", "amount": None}]},
    {"category": "missing_amount", "message": "Kavita ne paise diye", "intent": "add_entry",
     "entries": [{"customer": "Kavita", "type": "payment", "amount": None}]},
    {"category": "missing_amount", "message": "Imran ko 2 kg shahad udhaar", "intent": "add_entry",
     "entries": [{"customer": "Imran", "type": "credit", "amount": None}]},

    # ---------- spelling: typos and other spellings ----------
    {"category": "spelling", "message": "Sharma jee ko 1 kilo chini aur 2 sabbun udhar", "intent": "add_entry",
     "entries": [{"customer": "Sharma", "type": "credit", "amount": 125}]},
    {"category": "spelling", "message": "Gupta ne 300 rupaye dey diye", "intent": "add_entry",
     "entries": [{"customer": "Gupta", "type": "payment", "amount": 300}]},
    {"category": "spelling", "message": "Verma ji ko 2 ltr doodh aur 1 packt maggie udhar", "intent": "add_entry",
     "entries": [{"customer": "Verma", "type": "credit", "amount": 134}]},

    # ---------- question ----------
    {"category": "question", "message": "Sharma ji ka kitna baaki hai?", "intent": "ask_question", "entries": []},
    {"category": "question", "message": "sabse zyada kiska baaki hai?", "intent": "ask_question", "entries": []},
    {"category": "question", "message": "overdue customers ki list dikhao", "intent": "ask_question", "entries": []},

    # ---------- phone_update ----------
    {"category": "phone_update", "message": "Sharma ji ka number 9876543210 hai", "intent": "update_phone", "entries": []},
    {"category": "phone_update", "message": "Gupta ka phone number badal do, naya number 98765 43211", "intent": "update_phone", "entries": []},

    # ---------- reminders ----------
    {"category": "reminders", "message": "jinka paisa baaki hai unko reminder bhejo", "intent": "send_reminders", "entries": []},
    {"category": "reminders", "message": "reminders bhejo", "intent": "send_reminders", "entries": []},

    # ---------- unclear ----------
    {"category": "unclear", "message": "namaste", "intent": "unclear", "entries": []},
    {"category": "unclear", "message": "aaj mausam kaisa hai", "intent": "unclear", "entries": []},
]

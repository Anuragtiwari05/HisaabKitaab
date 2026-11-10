# i18n.py
# Job of this file: every fixed sentence the assistant says, in English,
# Hindi and Marathi. The shopkeeper picks a language in the website
# and the graph uses t("key", lang) to answer in that language.
# Sentences written by the AI model (answers, reminder messages) get the
# language through their prompts instead (see LANGUAGE_NAMES).

DEFAULT_LANGUAGE = "en"

# Language codes the app accepts
LANGUAGES = ("en", "hi", "mr")

# How we name the language to the AI model
LANGUAGE_NAMES = {
    "en": "English",
    "hi": "Hindi, written in Devanagari script",
    "mr": "Marathi, written in Devanagari script",
}

# key -> {language -> sentence}. {name} style parts are filled in by t().
TEXTS: dict[str, dict[str, str]] = {
    # ---------- questions asked when an entry is incomplete ----------
    "no_entries": {
        "en": "I could not understand that entry. Try: 'Sharma ji 2 kg dal udhaar' or 'Gupta paid 500'.",
        "hi": "मुझे यह एंट्री समझ नहीं आई। ऐसे लिखें: 'शर्मा जी को 2 किलो दाल उधार' या 'गुप्ता ने 500 दिए'।",
        "mr": "मला ही नोंद समजली नाही. असे लिहा: 'शर्मा जींना 2 किलो डाळ उधार' किंवा 'गुप्ता यांनी 500 दिले'.",
    },
    "ask_customer": {
        "en": "Which customer is this for: {what}?",
        "hi": "यह किस ग्राहक का है: {what}?",
        "mr": "हे कोणत्या ग्राहकाचे आहे: {what}?",
    },
    "ask_amount_payment": {
        "en": "How much did {name} pay?",
        "hi": "{name} ने कितने रुपये दिए?",
        "mr": "{name} यांनी किती रुपये दिले?",
    },
    "ask_amount_credit": {
        "en": "What is the amount for {name}'s {items}?",
        "hi": "{name} के {items} की रकम कितनी है?",
        "mr": "{name} यांच्या {items} ची रक्कम किती आहे?",
    },
    "amount_positive": {
        "en": "The amount for {name} must be more than 0. What is the correct amount?",
        "hi": "{name} की रकम 0 से ज़्यादा होनी चाहिए। सही रकम कितनी है?",
        "mr": "{name} यांची रक्कम 0 पेक्षा जास्त हवी. बरोबर रक्कम किती आहे?",
    },
    "word_goods": {"en": "goods", "hi": "सामान", "mr": "सामान"},
    "word_payment": {"en": "a payment", "hi": "भुगतान", "mr": "जमा"},
    # ---------- after saving entries ----------
    "saved_header": {"en": "Saved:", "hi": "लिख लिया:", "mr": "नोंद केली:"},
    "new_customer": {"en": "(new customer)", "hi": "(नया ग्राहक)", "mr": "(नवीन ग्राहक)"},
    "credit_saved": {
        "en": "{amount} udhaar recorded.",
        "hi": "{amount} उधार लिखा।",
        "mr": "{amount} उधार नोंदवले.",
    },
    "payment_saved": {
        "en": "{amount} payment received.",
        "hi": "{amount} भुगतान जमा किया।",
        "mr": "{amount} जमा केले.",
    },
    "from_price_list": {
        "en": "(Amount taken from the price list.)",
        "hi": "(रकम प्राइस लिस्ट से ली गई है।)",
        "mr": "(रक्कम किंमत यादीतून घेतली आहे.)",
    },
    "balance_due": {"en": "Balance now: {balance}.", "hi": "अब बाकी: {balance}।", "mr": "आता बाकी: {balance}."},
    "balance_clear": {"en": "Nothing pending now.", "hi": "अब कुछ बाकी नहीं।", "mr": "आता काही बाकी नाही."},
    "balance_advance": {
        "en": "This is {amount} in advance.",
        "hi": "यह {amount} एडवांस है।",
        "mr": "हे {amount} आगाऊ आहेत.",
    },
    "phone_not_saved": {
        "en": "(The phone number was not valid, so it was not saved.)",
        "hi": "(फोन नंबर सही नहीं था, इसलिए सेव नहीं किया।)",
        "mr": "(फोन नंबर बरोबर नव्हता, म्हणून सेव्ह केला नाही.)",
    },
    # ---------- phone update ----------
    "phone_help": {
        "en": "Write the customer's name and number together, like: 'Sharma's number is 9876543210'.",
        "hi": "ग्राहक का नाम और नंबर साथ में लिखें, जैसे: 'शर्मा का नंबर 9876543210 है'।",
        "mr": "ग्राहकाचे नाव आणि नंबर सोबत लिहा, जसे: 'शर्मा यांचा नंबर 9876543210 आहे'.",
    },
    "phone_invalid": {
        "en": "'{phone}' is not a valid number. Enter a 10 digit number starting with 6, 7, 8 or 9.",
        "hi": "'{phone}' सही नंबर नहीं है। 6, 7, 8 या 9 से शुरू होने वाला 10 अंकों का नंबर लिखें।",
        "mr": "'{phone}' हा बरोबर नंबर नाही. 6, 7, 8 किंवा 9 ने सुरू होणारा 10 अंकी नंबर लिहा.",
    },
    "phone_no_customer": {
        "en": "No customer named '{name}' was found. Check the name, or record their udhaar first.",
        "hi": "'{name}' नाम का कोई ग्राहक नहीं मिला। नाम जाँचें, या पहले उनका उधार लिखें।",
        "mr": "'{name}' नावाचा ग्राहक सापडला नाही. नाव तपासा, किंवा आधी त्यांचे उधार नोंदवा.",
    },
    "phone_saved": {
        "en": "**{name}**'s number is saved: {phone}.",
        "hi": "**{name}** का नंबर सेव हो गया: {phone}।",
        "mr": "**{name}** यांचा नंबर सेव्ह झाला: {phone}.",
    },
    # ---------- reminders ----------
    "no_reminders": {
        "en": "No pending reminders today",
        "hi": "आज कोई रिमाइंडर बाकी नहीं है",
        "mr": "आज कोणतेही रिमाइंडर बाकी नाहीत",
    },
    "skipped_note": {
        "en": "No reminder was made for these customers because their phone number is missing or invalid: {names}.",
        "hi": "इन ग्राहकों का फोन नंबर नहीं है या सही नहीं है, इसलिए रिमाइंडर नहीं बना: {names}।",
        "mr": "या ग्राहकांचा फोन नंबर नाही किंवा बरोबर नाही, म्हणून रिमाइंडर बनला नाही: {names}.",
    },
    "approval_intro": {
        "en": "{count} reminder(s) are ready. Please review them and approve or reject each one.",
        "hi": "{count} रिमाइंडर तैयार हैं। देखिए और हर एक को मंज़ूर या रद्द कीजिए।",
        "mr": "{count} रिमाइंडर तयार आहेत. पाहा आणि प्रत्येकाला मंजूर किंवा नाकारा.",
    },
    "approval_waiting": {
        "en": "Please approve or reject the reminders above first.",
        "hi": "पहले ऊपर के रिमाइंडर मंज़ूर या रद्द कीजिए।",
        "mr": "आधी वरील रिमाइंडर मंजूर किंवा नाकारा.",
    },
    "results_header": {"en": "Reminder results:", "hi": "रिमाइंडर का नतीजा:", "mr": "रिमाइंडरचा निकाल:"},
    "res_rejected": {"en": "Rejected, not sent.", "hi": "रद्द किया, भेजा नहीं।", "mr": "नाकारले, पाठवले नाही."},
    "res_invalid_phone": {
        "en": "The phone number is not valid, so it was not sent.",
        "hi": "फोन नंबर सही नहीं है, इसलिए नहीं भेजा।",
        "mr": "फोन नंबर बरोबर नाही, म्हणून पाठवले नाही.",
    },
    "res_link": {
        "en": "Approved. Tap the link to send on WhatsApp.",
        "hi": "मंज़ूर। WhatsApp से भेजने के लिए लिंक पर टैप करें।",
        "mr": "मंजूर. WhatsApp वर पाठवण्यासाठी लिंकवर टॅप करा.",
    },
    "res_sent": {"en": "Sent on WhatsApp.", "hi": "WhatsApp से भेज दिया।", "mr": "WhatsApp वर पाठवले."},
    "res_failed_link": {
        "en": "{reason}. You can send it yourself with the link.",
        "hi": "{reason}। आप लिंक से खुद भेज सकते हैं।",
        "mr": "{reason}. तुम्ही लिंकने स्वतः पाठवू शकता.",
    },
    "fallback_reminder": {
        "en": "Namaste {name} ji, a reminder from {shop}: {amount} is pending on your account. Please pay when convenient. Thank you!",
        "hi": "नमस्ते {name} जी, {shop} की ओर से याद दिलाना है कि आपका {amount} बाकी है। सुविधा होने पर दे दीजिए। धन्यवाद!",
        "mr": "नमस्कार {name} जी, {shop} कडून आठवण: तुमचे {amount} बाकी आहेत. सोयीनुसार द्या. धन्यवाद!",
    },
    # ---------- other ----------
    "agent_no_answer": {
        "en": "Sorry, I could not find an answer.",
        "hi": "माफ़ कीजिए, मुझे इसका जवाब नहीं मिला।",
        "mr": "क्षमा करा, मला याचे उत्तर सापडले नाही.",
    },
    "unclear": {
        "en": "I did not understand that. You can try:\n- 'Sharma ji 2 kg dal udhaar'\n- 'Gupta paid 500'\n- 'Who owes the most?'\n- 'Send reminders'",
        "hi": "मुझे समझ नहीं आया। आप ये कोशिश कर सकते हैं:\n- 'शर्मा जी को 2 किलो दाल उधार'\n- 'गुप्ता ने 500 दिए'\n- 'सबसे ज़्यादा किसका बाकी है?'\n- 'रिमाइंडर भेजो'",
        "mr": "मला समजले नाही. तुम्ही हे करून पाहू शकता:\n- 'शर्मा जींना 2 किलो डाळ उधार'\n- 'गुप्ता यांनी 500 दिले'\n- 'सर्वात जास्त कोणाचे बाकी आहे?'\n- 'रिमाइंडर पाठवा'",
    },
}


def clean_language(language: str | None) -> str:
    """Returns a supported language code, or English if it is missing or unknown."""
    return language if language in LANGUAGES else DEFAULT_LANGUAGE


def t(key: str, language: str | None = None, **params: object) -> str:
    """Looks up a sentence in the chosen language and fills in its {placeholders}."""
    text = TEXTS[key][clean_language(language)]
    return text.format(**params) if params else text

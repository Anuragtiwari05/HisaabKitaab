// i18n-setup.ts
// Job of this file: the words of the 3 step shop setup (/admin/setup), the stock stepper
// ([-] number [+]) and the "More" menu of the owner panel, in English, Hindi and Marathi.
// lib/i18n.ts adds them to the main dictionaries, so t("key") finds them like any other word.
// TypeScript checks that Hindi and Marathi have every key that English has here.
// (This file must not import lib/i18n.ts.)

export const en = {
  "nav.more": "More",

  "stock.dontTrack": "Don't track stock",
  "stock.less": "One less",
  "stock.more": "One more",

  "setup.title": "Set up your shop",
  "setup.stepOf": "Step {step} of 3",
  "setup.skip": "Skip setup",
  "setup.next": "Next",
  "setup.back": "Back",
  "setup.open": "Set up step by step",

  "setup.cat.title": "Create categories",
  "setup.cat.hint": "Add one or more, like Dairy or Snacks.",
  "setup.cat.label": "Category name",
  "setup.cat.placeholder": "for example Dairy",
  "setup.cat.add": "Add category",
  "setup.cat.yours": "Your categories",
  "setup.cat.need": "Add at least one category to continue.",

  "setup.prod.title": "Add products",
  "setup.prod.noCategory": "Add a category first.",
  "setup.prod.photo": "Photo (optional)",
  "setup.prod.photoLater": "Added when you save.",
  "setup.prod.photoFailed": "{name} was saved, but the photo could not be added. You can add it on the Products page.",
  "setup.prod.save": "Save product",
  "setup.prod.listTitle": "Added so far ({count})",

  "setup.share.title": "Your shop is ready",
  "setup.share.text": "Send this link or QR code to your customers.",
  "setup.dashboard": "Go to dashboard",
} as const;

export const hi: Record<keyof typeof en, string> = {
  "nav.more": "और",

  "stock.dontTrack": "स्टॉक की गिनती न रखें",
  "stock.less": "एक कम",
  "stock.more": "एक ज़्यादा",

  "setup.title": "अपनी दुकान शुरू करें",
  "setup.stepOf": "चरण {step} / 3",
  "setup.skip": "सेटअप छोड़ें",
  "setup.next": "आगे",
  "setup.back": "पीछे",
  "setup.open": "चरण-दर-चरण सेटअप करें",

  "setup.cat.title": "श्रेणियां बनाएं",
  "setup.cat.hint": "एक या ज़्यादा जोड़ें, जैसे डेयरी या स्नैक्स।",
  "setup.cat.label": "श्रेणी का नाम",
  "setup.cat.placeholder": "जैसे डेयरी",
  "setup.cat.add": "श्रेणी जोड़ें",
  "setup.cat.yours": "आपकी श्रेणियां",
  "setup.cat.need": "आगे बढ़ने के लिए कम से कम एक श्रेणी जोड़ें।",

  "setup.prod.title": "सामान जोड़ें",
  "setup.prod.noCategory": "पहले एक श्रेणी जोड़ें।",
  "setup.prod.photo": "फोटो (ज़रूरी नहीं)",
  "setup.prod.photoLater": "सेव करते ही जुड़ जाएगी।",
  "setup.prod.photoFailed": "{name} सेव हो गया, लेकिन फोटो नहीं जुड़ सकी। आप उसे सामान पेज पर जोड़ सकते हैं।",
  "setup.prod.save": "सामान सेव करें",
  "setup.prod.listTitle": "अब तक जोड़ा ({count})",

  "setup.share.title": "आपकी दुकान तैयार है",
  "setup.share.text": "यह लिंक या QR कोड अपने ग्राहकों को भेजें।",
  "setup.dashboard": "डैशबोर्ड पर जाएं",
};

export const mr: Record<keyof typeof en, string> = {
  "nav.more": "अधिक",

  "stock.dontTrack": "साठ्याची गणना ठेवू नका",
  "stock.less": "एक कमी",
  "stock.more": "एक जास्त",

  "setup.title": "तुमचे दुकान सुरू करा",
  "setup.stepOf": "पायरी {step} / 3",
  "setup.skip": "सेटअप वगळा",
  "setup.next": "पुढे",
  "setup.back": "मागे",
  "setup.open": "पायरी-पायरीने सेटअप करा",

  "setup.cat.title": "श्रेणी तयार करा",
  "setup.cat.hint": "एक किंवा अधिक जोडा, जसे डेअरी किंवा स्नॅक्स.",
  "setup.cat.label": "श्रेणीचे नाव",
  "setup.cat.placeholder": "उदा. डेअरी",
  "setup.cat.add": "श्रेणी जोडा",
  "setup.cat.yours": "तुमच्या श्रेणी",
  "setup.cat.need": "पुढे जाण्यासाठी किमान एक श्रेणी जोडा.",

  "setup.prod.title": "वस्तू जोडा",
  "setup.prod.noCategory": "आधी एक श्रेणी जोडा.",
  "setup.prod.photo": "फोटो (ऐच्छिक)",
  "setup.prod.photoLater": "सेव्ह करताच जोडला जाईल.",
  "setup.prod.photoFailed": "{name} सेव्ह झाले, पण फोटो जोडता आला नाही. तो तुम्ही वस्तू पानावर जोडू शकता.",
  "setup.prod.save": "वस्तू सेव्ह करा",
  "setup.prod.listTitle": "आतापर्यंत जोडलेल्या ({count})",

  "setup.share.title": "तुमचे दुकान तयार आहे",
  "setup.share.text": "ही लिंक किंवा QR कोड तुमच्या ग्राहकांना पाठवा.",
  "setup.dashboard": "डॅशबोर्डवर जा",
};

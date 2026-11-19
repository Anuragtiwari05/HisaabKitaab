// i18n-entry.ts
// Job of this file: the words of the home page ("/", the "Login as customer" card) and of the
// "Shop not found" page, in English, Hindi and Marathi.
// lib/i18n.ts adds them to the main dictionaries, so t("key") finds them like any other word.
// TypeScript checks that Hindi and Marathi have every key that English has here.
// (This file must not import lib/i18n.ts.)

export const en = {
  "entry.title": "Login as customer",
  "entry.shopIdLabel": "Enter the shop's ID",
  "entry.shopIdPlaceholder": "for example sharma-kirana",
  "entry.shopIdRequired": "Type a Shop ID first.",
  "entry.goToShop": "Go to shop",
  "entry.checking": "Checking...",
  "entry.shopNotFound": "Shop not found",
  "entry.shopkeeperLogin": "Login as shopkeeper",
  "entry.shopkeeperSignup": "Sign up as shopkeeper",
  "entry.opening": "Opening {name}...",
  "entry.notFoundTitle": "Shop not found",
  "entry.notFoundText": "There is no shop with the Shop ID \"{slug}\". Check the spelling, or ask the shop for its link.",
  "entry.tryAnother": "Try another Shop ID",
  "entry.changeShop": "Change shop",
  "entry.changeShopAria": "Choose a different shop",
} as const;

export const hi: Record<keyof typeof en, string> = {
  "entry.title": "ग्राहक के रूप में लॉग इन करें",
  "entry.shopIdLabel": "दुकान की आईडी लिखें",
  "entry.shopIdPlaceholder": "जैसे sharma-kirana",
  "entry.shopIdRequired": "पहले दुकान आईडी लिखें।",
  "entry.goToShop": "दुकान पर जाएं",
  "entry.checking": "जांच रहे हैं...",
  "entry.shopNotFound": "दुकान नहीं मिली",
  "entry.shopkeeperLogin": "दुकानदार के रूप में लॉग इन करें",
  "entry.shopkeeperSignup": "दुकानदार के रूप में साइन अप करें",
  "entry.opening": "{name} खुल रही है...",
  "entry.notFoundTitle": "दुकान नहीं मिली",
  "entry.notFoundText": "\"{slug}\" दुकान आईडी वाली कोई दुकान नहीं है। वर्तनी जांचें, या दुकान से उसका लिंक मांगें।",
  "entry.tryAnother": "दूसरी दुकान आईडी आज़माएं",
  "entry.changeShop": "दुकान बदलें",
  "entry.changeShopAria": "दूसरी दुकान चुनें",
};

export const mr: Record<keyof typeof en, string> = {
  "entry.title": "ग्राहक म्हणून लॉग इन करा",
  "entry.shopIdLabel": "दुकानाचा आयडी लिहा",
  "entry.shopIdPlaceholder": "उदा. sharma-kirana",
  "entry.shopIdRequired": "आधी दुकान आयडी लिहा.",
  "entry.goToShop": "दुकानात जा",
  "entry.checking": "तपासत आहे...",
  "entry.shopNotFound": "दुकान सापडली नाही",
  "entry.shopkeeperLogin": "दुकानदार म्हणून लॉग इन करा",
  "entry.shopkeeperSignup": "दुकानदार म्हणून साइन अप करा",
  "entry.opening": "{name} उघडत आहे...",
  "entry.notFoundTitle": "दुकान सापडली नाही",
  "entry.notFoundText": "\"{slug}\" दुकान आयडी असलेली कोणतीही दुकान नाही. स्पेलिंग तपासा, किंवा दुकानाकडून त्याची लिंक मागा.",
  "entry.tryAnother": "दुसरा दुकान आयडी वापरून पहा",
  "entry.changeShop": "दुकान बदला",
  "entry.changeShopAria": "दुसरे दुकान निवडा",
};

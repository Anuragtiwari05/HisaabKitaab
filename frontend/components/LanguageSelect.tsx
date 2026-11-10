"use client";

// LanguageSelect.tsx
// Job of this file: the language drop down at the very top of every page.
// English, Hindi or Marathi. The choice is saved in the browser and changes
// every word on the website, and the language of the assistant's replies.

import { LANGUAGES, setLang, useI18n, type Lang } from "@/lib/i18n";
import { ChevronDownIcon, GlobeIcon } from "./Icons";

export default function LanguageSelect() {
  const { lang, t } = useI18n();

  return (
    <div className="relative">
      <label htmlFor="language-select" className="sr-only">
        {t("app.language")}
      </label>
      <GlobeIcon width={18} height={18} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
      <select
        id="language-select"
        value={lang}
        onChange={(event) => setLang(event.target.value as Lang)}
        className="min-h-11 cursor-pointer appearance-none rounded-md border border-line-strong bg-surface py-2 pl-9 pr-9 font-medium hover:border-brand"
      >
        {LANGUAGES.map((language) => (
          <option key={language.code} value={language.code}>
            {language.label}
          </option>
        ))}
      </select>
      <ChevronDownIcon width={18} height={18} className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-muted" />
    </div>
  );
}

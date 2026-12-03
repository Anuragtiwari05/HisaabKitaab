"use client";

// LanguageSelect.tsx
// Job of this file: the language drop down at the very top of every page.
// English, Hindi or Marathi. The choice is saved in the browser and changes
// every word on the website, and the language of the assistant's replies.

import { LANGUAGES, setLang, useI18n, type Lang } from "@/lib/i18n";
import { ChevronDownIcon, GlobeIcon } from "./Icons";

export default function LanguageSelect({ compact = false }: { compact?: boolean }) {
  const { lang, t } = useI18n();

  return (
    <div className="relative w-fit">
      <label htmlFor="language-select" className="sr-only">
        {t("app.language")}
      </label>
      <GlobeIcon width={18} height={18} className={`pointer-events-none absolute top-1/2 -translate-y-1/2 text-muted ${compact ? "left-2 sm:left-3" : "left-3"}`} />
      <select
        id="language-select"
        value={lang}
        onChange={(event) => setLang(event.target.value as Lang)}
        className={`min-h-11 cursor-pointer appearance-none rounded-full border border-line-strong bg-surface py-2 font-medium hover:border-brand ${
          compact ? "pl-8 pr-6 text-base sm:pl-9 sm:pr-9" : "pl-9 pr-9 text-base"
        }`}
      >
        {LANGUAGES.map((language) => (
          <option key={language.code} value={language.code}>
            {language.label}
          </option>
        ))}
      </select>
      <ChevronDownIcon width={18} height={18} className={`pointer-events-none absolute top-1/2 -translate-y-1/2 text-muted ${compact ? "right-1 sm:right-3" : "right-3"}`} />
    </div>
  );
}

// read-aloud.ts
// Job of this file: the optional "Read replies aloud" feature. It uses the
// browser's built-in speech synthesis (speechSynthesis), so it needs no
// server and no key. The on/off choice is remembered in the browser and is
// OFF by default. It prefers an Indian voice for the chosen language.

import { useSyncExternalStore } from "react";
import type { Lang } from "./i18n";

const STORAGE_KEY = "hisaabkitaab-read-aloud";
const listeners = new Set<() => void>();
let enabled: boolean | null = null;

/** True if this browser can speak. */
export function canSpeak(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

function getEnabled(): boolean {
  if (enabled === null) {
    try {
      enabled = typeof window !== "undefined" && window.localStorage.getItem(STORAGE_KEY) === "on";
    } catch {
      enabled = false;
    }
  }
  return enabled;
}

/** Turns reading aloud on or off. Turning it off stops any speech right away. */
export function setReadAloud(value: boolean): void {
  enabled = value;
  try {
    window.localStorage.setItem(STORAGE_KEY, value ? "on" : "off");
  } catch {
    // Saving is only a bonus
  }
  if (!value && canSpeak()) window.speechSynthesis.cancel();
  listeners.forEach((listener) => listener());
}

/** React hook: is reading aloud switched on? */
export function useReadAloud(): boolean {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    getEnabled,
    () => false,
  );
}

// The voice language to look for, best match first
const VOICE_LANGUAGES: Record<Lang, string[]> = {
  en: ["en-IN", "en-GB", "en-US"],
  hi: ["hi-IN"],
  mr: ["mr-IN", "hi-IN"],
};

/** Finds the best voice for a language, or undefined to let the browser choose. */
function pickVoice(lang: Lang): SpeechSynthesisVoice | undefined {
  const voices = window.speechSynthesis.getVoices();
  for (const wanted of VOICE_LANGUAGES[lang]) {
    const match = voices.find((voice) => voice.lang.replace("_", "-").toLowerCase() === wanted.toLowerCase());
    if (match) return match;
  }
  return undefined;
}

/** Removes the formatting marks so they are not read out: **bold**, bullets and links. */
export function plainText(text: string): string {
  return text
    .replace(/https?:\/\/\S+/g, "")
    .replace(/\*\*/g, "")
    .replace(/^\s*[-*]\s+/gm, "")
    .replace(/\s+/g, " ")
    .trim();
}

/** Reads a reply aloud, in the voice that fits the chosen language. */
export function speak(text: string, lang: Lang): void {
  if (!canSpeak()) return;
  const spoken = plainText(text);
  if (!spoken) return;
  window.speechSynthesis.cancel(); // do not talk over an earlier reply
  const utterance = new SpeechSynthesisUtterance(spoken);
  const voice = pickVoice(lang);
  utterance.lang = voice?.lang ?? VOICE_LANGUAGES[lang][0];
  if (voice) utterance.voice = voice;
  window.speechSynthesis.speak(utterance);
}

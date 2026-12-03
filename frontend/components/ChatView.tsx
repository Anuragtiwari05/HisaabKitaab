"use client";

// ChatView.tsx
// Job of this file: the chat screen.
//   - the shopkeeper's messages on the right, the assistant's on the left
//   - Enter sends, Shift + Enter adds a new line
//   - a microphone button: tap to record a voice note, tap again to stop
//   - "Sun raha hoon..." while the voice note is heard, "Samajh raha hoon..." while it is understood
//   - an optional "Read replies aloud" switch in the header
//   - typing dots while waiting, and an error box with "Try again"
//   - on a wide screen a side panel with quick entries and today's numbers

import { useEffect, useRef, useState, useSyncExternalStore, type KeyboardEvent } from "react";
import { getDailyStats } from "@/lib/api";
import {
  reportProblem,
  retry,
  sendMessage,
  sendVoiceNote,
  startNewChat,
  useChat,
  type ChatItem,
  type Phase,
} from "@/lib/chat-store";
import { formatRupees, formatTime } from "@/lib/format";
import { useI18n, type Key } from "@/lib/i18n";
import { canSpeak, setReadAloud, speak, useReadAloud } from "@/lib/read-aloud";
import type { DailyPoint } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";
import { canRecord, MAX_RECORD_SECONDS, useVoiceRecorder } from "@/lib/useVoiceRecorder";
import ApprovalCard from "./ApprovalCard";
import { MicIcon, SendIcon, StopIcon, VolumeIcon } from "./Icons";
import SendResults from "./SendResults";
import SimpleMarkdown from "./SimpleMarkdown";
import { inputClass } from "./layout";
import { ErrorBox, Card, Stat } from "./ui";

// Messages the shopkeeper can tap to try the app (translated)
const EXAMPLE_KEYS: Key[] = ["chat.example1", "chat.example2", "chat.example3", "chat.example4"];

// How recent a reply must be to be read aloud (so old chat history is never read out)
const READ_ALOUD_MAX_AGE_MS = 20_000;

/** Checks a browser feature without breaking the server render (the server says "no"). */
function useBrowserFeature(check: () => boolean): boolean {
  return useSyncExternalStore(
    () => () => {},
    check,
    () => false,
  );
}

/** "0:07" for 7 seconds. */
function clock(seconds: number): string {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

/** The three bouncing dots shown while the assistant is working, with words for voice notes. */
function TypingIndicator({ phase }: { phase: Phase }) {
  const { t } = useI18n();
  const words = phase === "listening" ? t("voice.listening") : phase === "understanding" ? t("voice.understanding") : null;
  return (
    <div className="flex" role="status" aria-label={words ?? t("chat.typing")}>
      <div className="flex items-center gap-3 rounded-lg border border-line bg-surface shadow-card px-4 py-3">
        <span className="flex gap-1.5">
          {[0, 1, 2].map((dot) => (
            <span
              key={dot}
              className="size-2 rounded-full bg-muted"
              style={{ animation: "hk-fade 300ms ease-out both", animationDelay: `${dot * 0.15}s` }}
            />
          ))}
        </span>
        {words && <span className="font-medium text-muted">{words}</span>}
      </div>
    </div>
  );
}

/** When result cards are shown, the bullet lines in the text would only repeat them, so we drop those. */
function shownText(item: ChatItem): string {
  if (!item.results) return item.text;
  return item.text
    .split("\n")
    .filter((line) => !/^\s*[-*]\s/.test(line))
    .join("\n")
    .trim();
}

/** One message: who sent it, when, and the text (plus approval block or results). */
function Message({ item, busy }: { item: ChatItem; busy: boolean }) {
  const { t, locale } = useI18n();
  const isUser = item.role === "user";
  return (
    <div className={`flex flex-col ${isUser ? "items-end" : "items-start"}`}>
      <p className="mb-1 text-sm text-muted">
        {isUser ? t("chat.you") : t("chat.assistant")}
        {item.at ? ` · ${formatTime(item.at, locale)}` : ""}
      </p>
      <div
        className={`max-w-[92%] rounded-md px-4 py-3 md:max-w-[80%] ${
          isUser ? "bg-brand text-white" : "border border-line bg-surface text-ink"
        }`}
      >
        {isUser ? (
          <p className="whitespace-pre-wrap break-words">
            {/* A small microphone shows that this message was spoken */}
            {item.voice && <MicIcon width={16} height={16} className="mr-1.5 inline-block align-[-2px]" aria-label={t("voice.note")} aria-hidden={false} role="img" />}
            {item.text}
          </p>
        ) : (
          <SimpleMarkdown text={shownText(item)} />
        )}
        {item.approval && <ApprovalCard itemId={item.id} approval={item.approval} busy={busy} />}
        {item.results && <SendResults results={item.results} />}
      </div>
    </div>
  );
}

/** The list of example entries. Tapping one sends it. */
function QuickEntries() {
  const { t } = useI18n();
  return (
    <div>
      <p className="mb-3 text-muted">{t("chat.quickHint")}</p>
      <ul className="divide-y divide-line overflow-hidden rounded-lg border border-line bg-surface shadow-card">
        {EXAMPLE_KEYS.map((key) => (
          <li key={key}>
            <button
              type="button"
              onClick={() => sendMessage(t(key))}
              className="min-h-12 w-full px-4 py-2 text-left font-medium hover:bg-brand-soft"
            >
              {t(key)}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Loads today's numbers (the last day of the daily series). */
const loadToday = () => getDailyStats(7).then((series) => series[series.length - 1]);

/** Today's udhaar and payments, shown beside the chat on a wide screen. */
function TodaySnapshot({ today }: { today?: DailyPoint }) {
  const { t } = useI18n();
  return (
    <Card title={t("chat.todayTitle")}>
      <div className="grid grid-cols-2 gap-4">
        <Stat label={t("chat.todayGiven")} value={today ? formatRupees(today.credit) : "-"} tone="red" />
        <Stat label={t("chat.todayReceived")} value={today ? formatRupees(today.payment) : "-"} tone="green" />
      </div>
    </Card>
  );
}

export default function ChatView() {
  const { t, lang } = useI18n();
  const { items, busy, phase, error, canRetry } = useChat();
  const today = useAsync(loadToday);
  const [draft, setDraft] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const spokenRef = useRef<string | null>(null);

  const micAvailable = useBrowserFeature(canRecord);
  const speechAvailable = useBrowserFeature(canSpeak);
  const readAloud = useReadAloud();
  const recorder = useVoiceRecorder({ onAudio: sendVoiceNote, onProblem: reportProblem });

  // Scroll to the newest message whenever something is added
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [items.length, busy, error]);

  // Refresh today's numbers each time the assistant finishes answering
  const { reload: reloadToday } = today;
  useEffect(() => {
    if (!busy) reloadToday();
  }, [busy, reloadToday]);

  // Make the text box grow with the text, up to about 5 lines
  useEffect(() => {
    const box = inputRef.current;
    if (box) {
      box.style.height = "auto";
      box.style.height = `${Math.min(box.scrollHeight, 140)}px`;
    }
  }, [draft]);

  // Read a new reply aloud (only when the switch is on, and only fresh replies)
  useEffect(() => {
    const last = items[items.length - 1];
    if (!readAloud || !last || last.role !== "assistant" || last.id === spokenRef.current) return;
    if (last.at && Date.now() - last.at < READ_ALOUD_MAX_AGE_MS) {
      spokenRef.current = last.id;
      speak(last.text, lang);
    }
  }, [items, readAloud, lang]);

  /** Switches reading aloud on or off. */
  function toggleReadAloud() {
    spokenRef.current = items[items.length - 1]?.id ?? null; // do not read what is already on screen
    setReadAloud(!readAloud);
  }

  /** Sends what is typed and clears the box. */
  function submit() {
    if (!draft.trim() || busy || recorder.recording) return;
    sendMessage(draft);
    setDraft("");
  }

  /** Enter sends. Shift + Enter makes a new line. */
  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  }

  return (
    <div className="flex h-full">
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex h-16 shrink-0 items-center justify-between gap-2 border-b border-line bg-surface px-4 sm:px-6 lg:px-8">
          <h1 className="text-2xl font-bold">{t("chat.title")}</h1>
          <div className="flex items-center gap-2">
            {speechAvailable && (
              <button
                type="button"
                role="switch"
                aria-checked={readAloud}
                aria-label={t("chat.readAloud")}
                onClick={toggleReadAloud}
                className={`inline-flex min-h-10 items-center gap-2 rounded-md border px-3 text-sm font-medium ${
                  readAloud ? "border-brand bg-brand-soft text-brand" : "border-line-strong hover:bg-subtle"
                }`}
              >
                <VolumeIcon width={18} height={18} />
                <span className="hidden sm:inline">{t("chat.readAloud")}</span>
              </button>
            )}
            {items.length > 0 && (
              <button
                type="button"
                onClick={startNewChat}
                disabled={busy}
                className="min-h-10 rounded-md border border-line-strong px-3 text-sm font-medium hover:bg-subtle disabled:opacity-50"
              >
                {t("chat.newChat")}
              </button>
            )}
          </div>
        </div>

        <div
          role="log"
          aria-live="polite"
          aria-label={t("chat.conversation")}
          className="min-h-0 flex-1 space-y-4 overflow-y-auto px-4 py-4"
        >
          {items.length === 0 && !busy && (
            <div className="mx-auto max-w-lg">
              <p className="font-semibold">{t("chat.emptyTitle")}</p>
              <p className="mb-4 text-muted">{t("chat.emptyText")}</p>
              {/* On a wide screen the quick entries live in the side panel instead */}
              <div className="lg:hidden">
                <QuickEntries />
              </div>
            </div>
          )}
          {items.map((item) => (
            <Message key={item.id} item={item} busy={busy} />
          ))}
          {busy && <TypingIndicator phase={phase} />}
          {error && <ErrorBox messageKey={error} onRetry={canRetry ? retry : undefined} />}
          <div ref={bottomRef} />
        </div>

        <form
          onSubmit={(event) => {
            event.preventDefault();
            submit();
          }}
          className="flex shrink-0 items-end gap-2 border-t border-line bg-surface p-3"
        >
          {recorder.recording ? (
            // While recording: a red pulsing dot and a timer instead of the text box
            <div
              role="status"
              aria-label={t("voice.recording")}
              className="flex min-h-12 flex-1 items-center gap-3 rounded-md border border-credit/50 bg-credit-soft px-3"
            >
              <span className="size-3 shrink-0 animate-pulse rounded-full bg-credit" aria-hidden="true" />
              <span className="font-semibold tabular-nums text-credit">
                {clock(recorder.seconds)} / {clock(MAX_RECORD_SECONDS)}
              </span>
              <span className="hidden text-sm text-muted sm:inline">{t("voice.recordingHint")}</span>
            </div>
          ) : (
            <>
              <label htmlFor="chat-input" className="sr-only">
                {t("chat.inputLabel")}
              </label>
              <textarea
                id="chat-input"
                ref={inputRef}
                rows={1}
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                onKeyDown={onKeyDown}
                placeholder={t("chat.placeholder")}
                className={`${inputClass} max-h-36 flex-1 resize-none py-3 text-base`}
              />
            </>
          )}

          {micAvailable && (
            <button
              type="button"
              onClick={recorder.recording ? recorder.stop : recorder.start}
              disabled={busy}
              aria-label={recorder.recording ? t("voice.stop") : t("voice.record")}
              className={`flex size-12 shrink-0 items-center justify-center rounded-md border disabled:cursor-not-allowed disabled:opacity-50 ${
                recorder.recording
                  ? "border-credit bg-credit text-white hover:bg-credit/90"
                  : "border-line-strong text-ink hover:bg-subtle"
              }`}
            >
              {recorder.recording ? <StopIcon /> : <MicIcon />}
            </button>
          )}
          <button
            type="submit"
            disabled={busy || recorder.recording || !draft.trim()}
            aria-label={t("chat.send")}
            className="flex size-12 shrink-0 items-center justify-center rounded-md bg-brand text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:bg-line disabled:text-muted"
          >
            <SendIcon />
          </button>
        </form>
      </div>

      {/* Side panel, wide screens only */}
      <aside className="hidden w-80 shrink-0 space-y-4 overflow-y-auto border-l border-line bg-canvas p-4 lg:block">
        <TodaySnapshot today={today.data} />
        <Card title={t("chat.quickTitle")}>
          <QuickEntries />
        </Card>
      </aside>
    </div>
  );
}

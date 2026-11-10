"use client";

// ChatView.tsx
// Job of this file: the WhatsApp-like chat screen.
//   - shopkeeper messages on the right, assistant replies on the left
//   - Enter sends, Shift + Enter adds a new line
//   - typing dots while waiting, and an error box with "Try again"
//   - four example messages when the chat is empty

import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { retry, sendMessage, startNewChat, useChat, type ChatItem } from "@/lib/chat-store";
import ApprovalCard from "./ApprovalCard";
import { SendIcon } from "./Icons";
import SendResults from "./SendResults";
import SimpleMarkdown from "./SimpleMarkdown";
import { ErrorBox } from "./ui";

// Messages the shopkeeper can tap to try the app
const EXAMPLES = ["Sharma ji 2 kg dal udhaar", "Gupta ne 500 diye", "Sabse zyada kiska baaki hai?", "Reminders bhejo"];

/** The three bouncing dots shown while the assistant is thinking. */
function TypingIndicator() {
  return (
    <div className="flex" role="status" aria-label="HisaabKitaab is typing">
      <div className="flex gap-1.5 rounded-2xl rounded-bl-md bg-surface px-4 py-3 shadow-sm">
        {[0, 1, 2].map((dot) => (
          <span
            key={dot}
            className="size-2.5 rounded-full bg-muted"
            style={{ animation: "hk-bounce 1.2s infinite", animationDelay: `${dot * 0.15}s` }}
          />
        ))}
      </div>
    </div>
  );
}

/** One chat bubble (and the approval card or results that belong to it). */
function Bubble({ item, busy }: { item: ChatItem; busy: boolean }) {
  const isUser = item.role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[88%] rounded-2xl px-4 py-2.5 shadow-sm md:max-w-[75%] ${
          isUser ? "rounded-br-md bg-brand text-white" : "rounded-bl-md bg-surface text-ink"
        }`}
      >
        {isUser ? <p className="whitespace-pre-wrap break-words">{item.text}</p> : <SimpleMarkdown text={item.text} />}
        {item.approval && <ApprovalCard itemId={item.id} approval={item.approval} busy={busy} />}
        {item.results && <SendResults results={item.results} />}
      </div>
    </div>
  );
}

/** Shown when the chat is empty: a welcome and tappable examples. */
function Welcome() {
  return (
    <div className="mx-auto max-w-md pt-6 text-center">
      <p className="text-xl font-bold">Namaste! Aaj ka hisaab likhein?</p>
      <p className="mt-1 text-muted">Hinglish mein likhiye, jaise aap dukaan par bolte hain. Ya neeche se koi ek chuniye.</p>
      <div className="mt-5 grid gap-2">
        {EXAMPLES.map((example) => (
          <button
            key={example}
            type="button"
            onClick={() => sendMessage(example)}
            className="min-h-12 rounded-xl border border-line bg-surface px-4 text-left font-medium hover:border-brand hover:bg-brand-soft"
          >
            {example}
          </button>
        ))}
      </div>
    </div>
  );
}

export default function ChatView() {
  const { items, busy, error } = useChat();
  const [draft, setDraft] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Scroll to the newest message whenever something is added
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [items.length, busy, error]);

  // Make the text box grow with the text, up to about 5 lines
  useEffect(() => {
    const box = inputRef.current;
    if (box) {
      box.style.height = "auto";
      box.style.height = `${Math.min(box.scrollHeight, 140)}px`;
    }
  }, [draft]);

  /** Sends what is typed and clears the box. */
  function submit() {
    if (!draft.trim() || busy) return;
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
    <div className="flex h-full flex-col">
      <div className="flex shrink-0 items-center justify-between border-b border-line bg-surface px-4 py-2">
        <h1 className="text-lg font-bold">Chat</h1>
        {items.length > 0 && (
          <button
            type="button"
            onClick={startNewChat}
            disabled={busy}
            className="min-h-11 rounded-lg px-3 font-semibold text-brand hover:bg-brand-soft disabled:opacity-50"
          >
            Nayi chat
          </button>
        )}
      </div>

      <div role="log" aria-live="polite" aria-label="Conversation" className="min-h-0 flex-1 space-y-3 overflow-y-auto px-4 py-4">
        {items.length === 0 && !busy ? <Welcome /> : items.map((item) => <Bubble key={item.id} item={item} busy={busy} />)}
        {busy && <TypingIndicator />}
        {error && <ErrorBox message={error} onRetry={retry} />}
        <div ref={bottomRef} />
      </div>

      <form
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
        className="flex shrink-0 items-end gap-2 border-t border-line bg-surface p-3"
      >
        <label htmlFor="chat-input" className="sr-only">
          Apna message likhiye
        </label>
        <textarea
          id="chat-input"
          ref={inputRef}
          rows={1}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={onKeyDown}
          placeholder="Jaise: Sharma ji ne 500 diye"
          className="max-h-36 min-h-12 flex-1 resize-none rounded-2xl border border-line bg-canvas px-4 py-3 text-base"
        />
        <button
          type="submit"
          disabled={busy || !draft.trim()}
          aria-label="Send message"
          className="flex size-12 shrink-0 items-center justify-center rounded-full bg-brand text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:bg-line disabled:text-muted"
        >
          <SendIcon />
        </button>
      </form>
    </div>
  );
}

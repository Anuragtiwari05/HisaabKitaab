// chat-store.ts
// Job of this file: keep the whole chat (messages, thread_id, approval
// cards) in one place OUTSIDE the pages. That way the chat is still there
// when the shopkeeper opens Khata and comes back, and it is saved in the
// browser so a page refresh does not lose the conversation either.
// Pages read it with the useChat() hook.

import { useSyncExternalStore } from "react";
import { errorMessage, sendChat, sendDecisions } from "./api";
import type { ApprovalReminder, ChatResponse, SendResult } from "./types";

const STORAGE_KEY = "hisaabkitaab-chat";
const MAX_SAVED_MESSAGES = 60;

/** The approve or reject buttons of a group of drafted reminders. */
export interface ApprovalState {
  reminders: ApprovalReminder[];
  /** What the shopkeeper picked for each reminder so far. */
  choices: Record<number, "approve" | "reject">;
  /** True after the decisions were sent to the backend. */
  submitted: boolean;
}

/** One bubble in the chat. */
export interface ChatItem {
  id: string;
  role: "user" | "assistant";
  text: string;
  approval?: ApprovalState;
  results?: SendResult[];
}

export interface ChatState {
  /** Identifies the conversation on the backend (it remembers clarifications by this). */
  threadId: string;
  items: ChatItem[];
  /** True while we wait for the backend. */
  busy: boolean;
  /** A friendly error message, shown with a "Try again" button. */
  error: string | null;
}

// What the server renders (it has no browser storage): an empty chat
const SERVER_STATE: ChatState = { threadId: "", items: [], busy: false, error: null };

let state: ChatState | null = null;
// What the "Try again" button should do. Functions cannot be saved, so it lives here.
let retryAction: (() => void) | null = null;
const listeners = new Set<() => void>();

/** Makes a random id. Falls back to Math.random on very old browsers. */
function makeId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `id-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

/** Reads the saved chat from the browser, or starts a fresh one. */
function loadState(): ChatState {
  if (typeof window === "undefined") return SERVER_STATE;
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved) {
      const parsed = JSON.parse(saved) as Partial<ChatState>;
      if (typeof parsed.threadId === "string" && Array.isArray(parsed.items)) {
        return { threadId: parsed.threadId, items: parsed.items, busy: false, error: null };
      }
    }
  } catch {
    // Storage blocked or broken data: just start a new chat
  }
  return { threadId: makeId(), items: [], busy: false, error: null };
}

function current(): ChatState {
  if (state === null) state = loadState();
  return state;
}

/** Changes part of the state, tells every page, and saves the chat. */
function update(patch: Partial<ChatState>): void {
  state = { ...current(), ...patch };
  try {
    const { threadId, items } = state;
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ threadId, items: items.slice(-MAX_SAVED_MESSAGES) }));
  } catch {
    // Saving is only a bonus, the chat still works without it
  }
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** React hook: gives the current chat state and re-renders when it changes. */
export function useChat(): ChatState {
  return useSyncExternalStore(subscribe, current, () => SERVER_STATE);
}

function addItem(item: Omit<ChatItem, "id">): void {
  update({ items: [...current().items, { id: makeId(), ...item }] });
}

/** True if this approval is already on screen and not decided yet. */
function alreadyAskingFor(reminders: ApprovalReminder[]): boolean {
  const wanted = reminders.map((r) => r.reminder_id).join(",");
  return current().items.some(
    (item) =>
      item.approval &&
      !item.approval.submitted &&
      item.approval.reminders.map((r) => r.reminder_id).join(",") === wanted,
  );
}

/** Shows the backend's answer as an assistant bubble. */
function addAssistantReply(response: ChatResponse): void {
  const showCard = response.approval !== null && !alreadyAskingFor(response.approval.reminders);
  addItem({
    role: "assistant",
    text: response.reply,
    approval:
      showCard && response.approval
        ? { reminders: response.approval.reminders, choices: {}, submitted: false }
        : undefined,
    results: response.sent_results.length > 0 ? response.sent_results : undefined,
  });
}

/** Sends a message to the backend and shows the answer (or an error). */
async function deliver(text: string): Promise<void> {
  update({ busy: true, error: null });
  retryAction = null;
  try {
    addAssistantReply(await sendChat(text, current().threadId));
    update({ busy: false });
  } catch (error) {
    retryAction = () => void deliver(text);
    update({ busy: false, error: errorMessage(error) });
  }
}

/** The shopkeeper typed a message. */
export function sendMessage(text: string): void {
  const message = text.trim();
  if (!message || current().busy) return;
  addItem({ role: "user", text: message });
  void deliver(message);
}

/** Runs the last failed action again ("Try again" button). */
export function retry(): void {
  retryAction?.();
}

/** The shopkeeper tapped Approve or Reject on one reminder. */
export function chooseReminder(itemId: string, reminderId: number, choice: "approve" | "reject"): void {
  update({
    items: current().items.map((item) =>
      item.id === itemId && item.approval && !item.approval.submitted
        ? { ...item, approval: { ...item.approval, choices: { ...item.approval.choices, [reminderId]: choice } } }
        : item,
    ),
  });
}

/** Sends all the approve or reject choices of one approval card. */
export async function submitDecisions(itemId: string): Promise<void> {
  const item = current().items.find((candidate) => candidate.id === itemId);
  if (!item?.approval || item.approval.submitted || current().busy) return;

  const approval = item.approval;
  const decisions = approval.reminders.map((reminder) => ({
    reminder_id: reminder.reminder_id,
    approved: approval.choices[reminder.reminder_id] === "approve",
  }));

  update({ busy: true, error: null });
  retryAction = null;
  try {
    const response = await sendDecisions(current().threadId, decisions);
    update({
      items: current().items.map((candidate) =>
        candidate.id === itemId && candidate.approval
          ? { ...candidate, approval: { ...candidate.approval, submitted: true } }
          : candidate,
      ),
    });
    addAssistantReply(response);
    update({ busy: false });
  } catch (error) {
    retryAction = () => void submitDecisions(itemId);
    update({ busy: false, error: errorMessage(error) });
  }
}

/** Starts a brand new conversation (new thread_id, empty chat). */
export function startNewChat(): void {
  retryAction = null;
  update({ threadId: makeId(), items: [], busy: false, error: null });
}

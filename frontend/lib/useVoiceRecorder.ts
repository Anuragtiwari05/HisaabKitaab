// useVoiceRecorder.ts
// Job of this file: record the shopkeeper's voice with the browser's
// MediaRecorder. Tap once to start, tap again to stop. It stops by itself
// at the time limit. When recording ends it hands over the audio (a Blob),
// or tells what went wrong (no permission, no microphone, too short).
// The audio only lives in memory, in the browser, until it is sent.

import { useCallback, useEffect, useRef, useState } from "react";
import type { Key } from "./i18n";

/** Sarvam's real-time speech API accepts audio up to 30 seconds, so we stop there. */
export const MAX_RECORD_SECONDS = 30;
/** A recording shorter than this is almost certainly a mistaken tap. */
const MIN_RECORD_SECONDS = 1;

// Formats to try, best first. Chrome and Edge record WebM, Safari records MP4.
const PREFERRED_TYPES = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"];

/** True if this browser can record audio. */
export function canRecord(): boolean {
  return typeof window !== "undefined" && typeof MediaRecorder !== "undefined" && !!navigator.mediaDevices?.getUserMedia;
}

/** Turns a failed getUserMedia call into the translation key of a friendly message. */
function microphoneProblem(error: unknown): Key {
  const name = error instanceof DOMException ? error.name : "";
  if (name === "NotAllowedError" || name === "SecurityError") return "error.micDenied";
  if (name === "NotFoundError" || name === "OverconstrainedError") return "error.noMic";
  return "error.micFailed";
}

export function useVoiceRecorder({
  onAudio,
  onProblem,
}: {
  /** Called with the finished recording. */
  onAudio: (audio: Blob) => void;
  /** Called with a translation key when something goes wrong. */
  onProblem: (key: Key) => void;
}) {
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const startedRef = useRef(0);

  /** Switches the microphone off and stops the timer. */
  const cleanUp = useCallback(() => {
    if (timerRef.current !== null) window.clearInterval(timerRef.current);
    timerRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
  }, []);

  /** Stops recording. The "stop" event then delivers the audio. */
  const stop = useCallback(() => {
    if (recorderRef.current?.state === "recording") recorderRef.current.stop();
  }, []);

  /** Asks for the microphone and starts recording. */
  const start = useCallback(async () => {
    if (!canRecord()) {
      onProblem("error.micFailed");
      return;
    }
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (error) {
      onProblem(microphoneProblem(error));
      return;
    }

    const mimeType = PREFERRED_TYPES.find((type) => MediaRecorder.isTypeSupported(type));
    const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    streamRef.current = stream;
    recorderRef.current = recorder;
    chunksRef.current = [];

    recorder.ondataavailable = (event) => {
      if (event.data.size > 0) chunksRef.current.push(event.data);
    };
    recorder.onstop = () => {
      const length = (Date.now() - startedRef.current) / 1000;
      cleanUp();
      setRecording(false);
      const audio = new Blob(chunksRef.current, { type: recorder.mimeType || mimeType || "audio/webm" });
      chunksRef.current = [];
      if (length < MIN_RECORD_SECONDS || audio.size === 0) onProblem("error.tooShort");
      else onAudio(audio);
    };

    startedRef.current = Date.now();
    setSeconds(0);
    setRecording(true);
    recorder.start();
    // Update the timer, and stop by ourselves at the limit
    timerRef.current = window.setInterval(() => {
      const elapsed = Math.floor((Date.now() - startedRef.current) / 1000);
      setSeconds(Math.min(elapsed, MAX_RECORD_SECONDS));
      if (elapsed >= MAX_RECORD_SECONDS) stop();
    }, 250);
  }, [cleanUp, onAudio, onProblem, stop]);

  // If the page closes while recording, switch the microphone off
  useEffect(() => cleanUp, [cleanUp]);

  return { recording, seconds, start, stop };
}

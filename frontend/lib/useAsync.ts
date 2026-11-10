// useAsync.ts
// Job of this file: one small hook that loads data from the backend and
// tells the page whether it is loading, failed, or ready.
// It also gives a reload() function for the "Try again" button.
// While reloading it keeps the old data on screen, so nothing jumps.

import { useCallback, useEffect, useState } from "react";

interface AsyncState<T> {
  data?: T;
  /** The error that was thrown (turn it into text with errorKey). */
  error?: unknown;
  loading: boolean;
}

/**
 * Runs `load` when the page opens (and again when `load` changes).
 * `load` must be a stable function: a function from api.ts, or one wrapped in useCallback.
 */
export function useAsync<T>(load: () => Promise<T>) {
  const [state, setState] = useState<AsyncState<T>>({ loading: true });
  // Changing this number makes the effect below run again
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    // If the page closes before the answer arrives, ignore the answer
    let cancelled = false;
    load()
      .then((data) => {
        if (!cancelled) setState({ data, loading: false });
      })
      .catch((error: unknown) => {
        if (!cancelled) setState((previous) => ({ data: previous.data, error, loading: false }));
      });
    return () => {
      cancelled = true;
    };
  }, [load, attempt]);

  /** Loads again, keeping the current data visible while waiting. */
  const reload = useCallback(() => {
    setState((previous) => ({ data: previous.data, loading: true }));
    setAttempt((count) => count + 1);
  }, []);

  return { ...state, reload };
}

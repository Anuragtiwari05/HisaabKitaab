"use client";

// PasswordPanel.tsx
// Job of this file: the "Change password" panel of the Settings page. The current password must be
// right (the server says wrong_password with a 401), the new one needs at least 8 characters.

import { useState, type FormEvent } from "react";
import { changePassword } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import { ownerErrorKey } from "@/lib/owner-errors";
import Field from "./owner/Field";
import { Panel } from "./ui";

export default function PasswordPanel() {
  const { t } = useI18n();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<{ box: "current" | "next" | "general"; key: Key } | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (busy || !current || !next) return;
    setBusy(true);
    setError(null);
    setDone(false);
    try {
      await changePassword(current, next);
      setCurrent("");
      setNext("");
      setDone(true);
    } catch (problem) {
      const key = ownerErrorKey(problem);
      setError({ box: key === "owner.err.wrong_password" ? "current" : key.startsWith("owner.err.password_") ? "next" : "general", key });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Panel title={t("settings.passwordPanel")}>
      <form onSubmit={submit} noValidate className="max-w-xl">
        <Field
          label={t("settings.currentPassword")}
          secret
          value={current}
          onChange={(event) => setCurrent(event.target.value)}
          autoComplete="current-password"
          error={error?.box === "current" ? t(error.key) : null}
        />
        <Field
          label={t("settings.newPassword")}
          secret
          value={next}
          onChange={(event) => setNext(event.target.value)}
          autoComplete="new-password"
          help={t("owner.signup.passwordHint")}
          error={error?.box === "next" ? t(error.key) : null}
        />
        {error?.box === "general" && (
          <p role="alert" className="mb-4 rounded-md border border-credit/40 bg-credit-soft px-3 py-2 text-credit">
            {t(error.key)}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="submit"
            disabled={busy || !current || !next}
            className="min-h-12 rounded-md bg-brand px-6 font-semibold text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-60"
          >
            {t("settings.changePassword")}
          </button>
          <p role="status" className="font-medium text-payment">
            {done ? t("settings.passwordChanged") : ""}
          </p>
        </div>
      </form>
    </Panel>
  );
}

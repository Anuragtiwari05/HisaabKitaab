"use client";

// owner/Field.tsx
// Job of this file: one labelled form box for the owner pages, so every box looks and behaves the same:
// a visible label, an optional help line, an error line (aria-invalid + role alert), an optional text
// before the box (like +91), and a show/hide button for passwords. Reused by sign up, login,
// forgot password and settings.

import { useId, useState, type InputHTMLAttributes, type ReactNode } from "react";
import { useI18n } from "@/lib/i18n";
import { EyeIcon, EyeOffIcon } from "../Icons";

interface FieldProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "id" | "className"> {
  label: string;
  /** A short help line under the box. */
  help?: ReactNode;
  /** An error message. When it is set the box is marked invalid. */
  error?: string | null;
  /** Text shown inside the box on the left, for example "+91". */
  prefix?: string;
  /** Makes it a password box with a show/hide button. */
  secret?: boolean;
  /** Something shown under the box (the Shop ID availability message). */
  status?: ReactNode;
}

export default function Field({ label, help, error, prefix, secret = false, status, type, ...input }: FieldProps) {
  const { t } = useI18n();
  const base = useId();
  const [shown, setShown] = useState(false);
  const helpId = `${base}-help`;
  const errorId = `${base}-error`;
  const describedBy = [help ? helpId : "", error ? errorId : "", status !== undefined ? `${base}-status` : ""].filter(Boolean).join(" ");

  return (
    <div className="mb-4">
      <label htmlFor={base} className="mb-1 block font-medium">
        {label}
      </label>
      <div className="relative flex">
        {prefix && (
          <span className="flex min-h-12 items-center rounded-l-md border border-r-0 border-line-strong bg-subtle px-3 text-muted">
            {prefix}
          </span>
        )}
        <input
          id={base}
          type={secret ? (shown ? "text" : "password") : type}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy || undefined}
          className={`min-h-12 w-full min-w-0 border border-line-strong bg-surface px-3 hover:border-ink/40 ${
            prefix ? "rounded-r-md" : "rounded-md"
          } ${secret ? "pr-12" : ""} ${error ? "border-credit" : ""}`}
          {...input}
        />
        {secret && (
          <button
            type="button"
            onClick={() => setShown((value) => !value)}
            aria-label={shown ? t("owner.hidePassword") : t("owner.showPassword")}
            aria-pressed={shown}
            className="absolute right-0 top-0 flex size-12 items-center justify-center rounded-md text-muted hover:text-ink"
          >
            {shown ? <EyeOffIcon width={20} height={20} /> : <EyeIcon width={20} height={20} />}
          </button>
        )}
      </div>
      {status !== undefined && (
        <div id={`${base}-status`} aria-live="polite" className="mt-1 min-h-6">
          {status}
        </div>
      )}
      {help && (
        <p id={helpId} className="mt-1 text-sm text-muted">
          {help}
        </p>
      )}
      {error && (
        <p id={errorId} role="alert" className="mt-1 text-sm font-medium text-credit">
          {error}
        </p>
      )}
    </div>
  );
}

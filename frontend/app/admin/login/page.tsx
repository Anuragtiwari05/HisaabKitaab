"use client";

// admin/login/page.tsx
// Job of this file: the shopkeeper login. One password box. On success the
// server sets a login cookie (valid for 7 days) and we open the chat.
// If the shopkeeper is already logged in, we skip straight to the chat.

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import LanguageSelect from "@/components/LanguageSelect";
import { ApiError, errorKey, getLoginStatus, login } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";

export default function LoginPage() {
  const router = useRouter();
  const { lang, t } = useI18n();
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorText, setErrorText] = useState<Key | null>(null);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  // Already logged in? Go straight to the chat
  useEffect(() => {
    getLoginStatus()
      .then((status) => {
        if (status.logged_in) router.replace("/admin/chat/");
      })
      .catch(() => {
        // The server cannot be reached: stay on this page
      });
  }, [router]);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (busy || !password) return;
    setBusy(true);
    setErrorText(null);
    try {
      await login(password);
      router.replace("/admin/chat/");
    } catch (error) {
      // 401 = wrong password, 429 = too many tries, anything else = network or server problem
      if (error instanceof ApiError && error.code === "unauthorized") setErrorText("error.wrongPassword");
      else if (error instanceof ApiError && error.code === "busy") setErrorText("error.tooManyTries");
      else setErrorText(errorKey(error));
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="flex h-14 items-center justify-between px-4">
        <Link href="/" className="inline-flex min-h-11 items-center font-medium text-brand hover:underline">
          {t("login.backToShop")}
        </Link>
        <LanguageSelect />
      </header>

      <main className="flex flex-1 items-start justify-center px-4 pb-10 pt-6 md:items-center md:pt-0">
        <form onSubmit={submit} className="w-full max-w-sm rounded-md border border-line bg-surface p-6" noValidate>
          <p className="text-2xl font-bold text-brand">HisaabKitaab</p>
          <h1 className="mt-4 text-[22px] font-semibold leading-tight">{t("login.title")}</h1>
          <p className="mb-5 mt-1 text-muted">{t("login.subtitle")}</p>

          <label htmlFor="admin-password" className="mb-1 block font-medium">
            {t("login.password")}
          </label>
          <input
            id="admin-password"
            type="password"
            autoComplete="current-password"
            autoFocus
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            aria-invalid={errorText !== null}
            aria-describedby={errorText ? "login-error" : undefined}
            className="min-h-12 w-full rounded-md border border-line-strong bg-surface px-3 hover:border-ink/40"
          />

          {errorText && (
            <p id="login-error" role="alert" className="mt-3 rounded-md border border-credit/40 bg-credit-soft px-3 py-2 text-credit">
              {t(errorText)}
            </p>
          )}

          <button
            type="submit"
            disabled={busy || !password}
            className="mt-5 min-h-12 w-full rounded-md bg-brand px-4 font-semibold text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-60"
          >
            {busy ? t("login.submitting") : t("login.submit")}
          </button>
        </form>
      </main>
    </div>
  );
}

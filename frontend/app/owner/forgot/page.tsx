"use client";

// owner/forgot/page.tsx
// Job of this file: "Forgot password" at /owner/forgot/. The owner types the Shop ID, ONE unused
// recovery code (each code works once) and a new password. The server then sets the password and
// logs the owner in, and we show how many recovery codes are left.

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import Field from "@/components/owner/Field";
import OwnerFrame from "@/components/owner/OwnerFrame";
import { recoverPassword } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import { ownerErrorField, ownerErrorKey } from "@/lib/owner-errors";
import { usePrefilledShopId } from "@/lib/use-prefilled-shop-id";

/** Below this many codes the page asks the owner to make new ones. */
const LOW_CODES = 3;

export default function OwnerForgotPage() {
  const router = useRouter();
  const { t } = useI18n();
  // What the owner typed; until they type, the Shop ID that was filled in for them is used
  const [typedId, setTypedId] = useState<string | null>(null);
  const prefilledId = usePrefilledShopId();
  const shopId = typedId ?? prefilledId;
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [repeat, setRepeat] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorText, setErrorText] = useState<Key | null>(null);
  const [passwordError, setPasswordError] = useState<Key | null>(null);
  const [codesLeft, setCodesLeft] = useState<number | null>(null);

  const mismatch = repeat !== "" && repeat !== password;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (busy || !shopId.trim() || !code.trim() || !password || password !== repeat) return;
    setBusy(true);
    setErrorText(null);
    setPasswordError(null);
    try {
      const answer = await recoverPassword(shopId.trim(), code.trim(), password);
      setCodesLeft(answer.codes_left);
    } catch (error) {
      const key = ownerErrorKey(error);
      if (ownerErrorField(error) === "password") setPasswordError(key);
      else setErrorText(key);
    } finally {
      setBusy(false);
    }
  };

  // ----- Done: the owner is logged in -----
  if (codesLeft !== null) {
    const advice: Key | null = codesLeft === 0 ? "owner.forgot.codesNone" : codesLeft < LOW_CODES ? "owner.forgot.codesLow" : null;
    return (
      <OwnerFrame>
        <h1 className="mt-4 text-[22px] font-semibold leading-tight">{t("owner.forgot.doneTitle")}</h1>
        <p className="mt-1 text-muted">{t("owner.forgot.doneText")}</p>
        <p className="mt-4">{t("owner.forgot.codesLeft", { count: codesLeft })}</p>
        {advice && (
          <p role="status" className="mt-3 rounded-md border border-warn/40 bg-warn-soft px-3 py-2 text-warn">
            {t(advice, { count: codesLeft })}
          </p>
        )}
        <button
          type="button"
          onClick={() => router.replace(advice ? "/admin/settings/" : "/admin/dashboard/")}
          className="mt-5 min-h-12 w-full rounded-md bg-brand px-4 font-semibold text-white hover:bg-brand-dark"
        >
          {t("owner.forgot.dashboard")}
        </button>
      </OwnerFrame>
    );
  }

  return (
    <OwnerFrame>
      <form onSubmit={submit} noValidate>
        <h1 className="mt-4 text-[22px] font-semibold leading-tight">{t("owner.forgot.title")}</h1>
        <p className="mb-5 mt-1 text-muted">{t("owner.forgot.subtitle")}</p>

        <Field
          label={t("owner.shopId")}
          value={shopId}
          onChange={(event) => setTypedId(event.target.value)}
          placeholder={t("owner.shopIdPlaceholder")}
          autoComplete="username"
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
        />
        <Field
          label={t("owner.forgot.code")}
          value={code}
          onChange={(event) => setCode(event.target.value)}
          autoComplete="off"
          autoCapitalize="characters"
          autoCorrect="off"
          spellCheck={false}
          help={t("owner.forgot.codeHint")}
        />
        <Field
          label={t("owner.forgot.newPassword")}
          secret
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          autoComplete="new-password"
          error={passwordError ? t(passwordError) : null}
        />
        <Field
          label={t("owner.forgot.repeat")}
          secret
          value={repeat}
          onChange={(event) => setRepeat(event.target.value)}
          autoComplete="new-password"
          error={mismatch ? t("owner.forgot.mismatch") : null}
        />

        {errorText && (
          <p role="alert" className="mb-4 rounded-md border border-credit/40 bg-credit-soft px-3 py-2 text-credit">
            {t(errorText)}
          </p>
        )}

        <button
          type="submit"
          disabled={busy || !shopId.trim() || !code.trim() || !password || password !== repeat}
          className="min-h-12 w-full rounded-md bg-brand px-4 font-semibold text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-60"
        >
          {busy ? t("owner.forgot.submitting") : t("owner.forgot.submit")}
        </button>

        <Link href="/owner/login/" className="mt-3 inline-flex min-h-11 items-center font-medium text-brand hover:underline">
          {t("owner.forgot.backToLogin")}
        </Link>
      </form>
    </OwnerFrame>
  );
}

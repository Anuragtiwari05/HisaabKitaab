"use client";

// owner/login/page.tsx
// Job of this file: the shop owner login at /owner/login/. Shop ID and password.
// The Shop ID box is filled in for the owner: from the address (?shop=my-shop, used by the
// "Shop login" button on a shop page), or else from the shop this browser used last.
// On success the server sets a login cookie (valid for 7 days) and we open the dashboard.
// If the owner is already logged in, we skip straight to the dashboard.

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import Field from "@/components/owner/Field";
import OwnerFrame from "@/components/owner/OwnerFrame";
import { getLoginStatus, login } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import { ownerErrorKey } from "@/lib/owner-errors";
import { usePrefilledShopId } from "@/lib/use-prefilled-shop-id";

export default function OwnerLoginPage() {
  const router = useRouter();
  const { t } = useI18n();
  // What the owner typed; until they type, the Shop ID that was filled in for them is used
  const [typedId, setTypedId] = useState<string | null>(null);
  const prefilledId = usePrefilledShopId();
  const shopId = typedId ?? prefilledId;
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorText, setErrorText] = useState<Key | null>(null);

  // Skip this page when the owner is already logged in
  useEffect(() => {
    getLoginStatus()
      .then((status) => {
        if (status.logged_in) router.replace("/admin/dashboard/");
      })
      .catch(() => {
        // The server cannot be reached: stay on this page
      });
  }, [router]);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (busy || !shopId.trim() || !password) return;
    setBusy(true);
    setErrorText(null);
    try {
      await login(shopId.trim(), password);
      router.replace("/admin/dashboard/");
    } catch (error) {
      setErrorText(ownerErrorKey(error));
      setBusy(false);
    }
  };

  return (
    <OwnerFrame>
      <form onSubmit={submit} noValidate>
        <h1 className="mt-4 text-[22px] font-semibold leading-tight">{t("owner.login.title")}</h1>
        <p className="mb-5 mt-1 text-muted">{t("owner.login.subtitle")}</p>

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
          label={t("owner.password")}
          secret
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          autoComplete="current-password"
        />

        {errorText && (
          <p role="alert" className="mb-4 rounded-md border border-credit/40 bg-credit-soft px-3 py-2 text-credit">
            {t(errorText)}
          </p>
        )}

        <button
          type="submit"
          disabled={busy || !shopId.trim() || !password}
          className="min-h-12 w-full rounded-md bg-brand px-4 font-semibold text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-60"
        >
          {busy ? t("owner.login.submitting") : t("owner.login.submit")}
        </button>

        <div className="mt-4 flex flex-col gap-1">
          <Link href="/owner/forgot/" className="inline-flex min-h-11 items-center font-medium text-brand hover:underline">
            {t("owner.login.forgot")}
          </Link>
          <Link href="/owner/signup/" className="inline-flex min-h-11 items-center font-medium text-brand hover:underline">
            {t("owner.login.create")}
          </Link>
        </div>
      </form>
    </OwnerFrame>
  );
}

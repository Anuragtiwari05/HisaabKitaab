"use client";

// owner/signup/page.tsx
// Job of this file: a new shop owner creates their shop at /owner/signup/.
//   Step 1  the form. The Shop ID box checks LIVE (after a short pause in typing) whether the
//           Shop ID is free, and says why when it is not.
//   Step 2  the 8 one-time recovery codes. They are shown only once, so the owner must tick
//           "I have saved these codes" before the Continue button works.
// The server creates the shop, logs the owner in (login cookie) and sends the codes.

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import Field from "@/components/owner/Field";
import OwnerFrame from "@/components/owner/OwnerFrame";
import RecoveryCodes from "@/components/owner/RecoveryCodes";
import { checkShopId, getLoginStatus, signup } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import { ownerErrorField, ownerErrorKey, shopIdReasonKey } from "@/lib/owner-errors";

type Availability = { state: "idle" } | { state: "checking" } | { state: "available" } | { state: "problem"; reason: string | null };

/** The answer of the server for ONE Shop ID (an answer for an older text is simply not used). */
interface Answer {
  id: string;
  outcome: "available" | "problem" | "unknown";
  reason: string | null;
}

/** The ten digits of a typed WhatsApp number (a leading 91 or +91 is dropped). */
function tenDigits(text: string): string {
  const digits = text.replace(/\D/g, "");
  return digits.length === 12 && digits.startsWith("91") ? digits.slice(2) : digits;
}

export default function OwnerSignupPage() {
  const router = useRouter();
  const { t } = useI18n();
  const [form, setForm] = useState({ shopId: "", shopName: "", ownerName: "", whatsapp: "", address: "", phone: "", password: "" });
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [busy, setBusy] = useState(false);
  // The error of one box (by the server's field name) and a general error
  const [fieldError, setFieldError] = useState<{ field: string; key: Key } | null>(null);
  const [generalError, setGeneralError] = useState<Key | null>(null);
  const [created, setCreated] = useState<{ codes: string[]; shopName: string; shopId: string } | null>(null);
  const [saved, setSaved] = useState(false);

  const set = (name: keyof typeof form) => (event: { target: { value: string } }) =>
    setForm((previous) => ({ ...previous, [name]: event.target.value }));

  // A logged in owner has no reason to be here
  useEffect(() => {
    getLoginStatus()
      .then((status) => {
        if (status.logged_in) router.replace("/admin/dashboard/");
      })
      .catch(() => {
        // The server cannot be reached: stay on this page
      });
  }, [router]);

  // The live Shop ID check, 350 ms after the last key. The answer is saved WITH the Shop ID it is
  // about, so an answer for older text is never shown for newer text.
  const currentId = form.shopId.trim().toLowerCase();
  useEffect(() => {
    if (!currentId) return;
    let cancelled = false;
    const timer = setTimeout(() => {
      checkShopId(currentId)
        .then((reply) => {
          if (!cancelled) setAnswer({ id: currentId, outcome: reply.available ? "available" : "problem", reason: reply.reason });
        })
        .catch(() => {
          // The check could not run; the server checks again when the form is sent
          if (!cancelled) setAnswer({ id: currentId, outcome: "unknown", reason: null });
        });
    }, 350);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [currentId]);

  const availability: Availability =
    !currentId || (answer?.id === currentId && answer.outcome === "unknown")
      ? { state: "idle" }
      : answer?.id !== currentId
        ? { state: "checking" }
        : answer.outcome === "available"
          ? { state: "available" }
          : { state: "problem", reason: answer.reason };

  const idStatus = (() => {
    if (availability.state === "checking") return <p className="text-sm text-muted">{t("owner.id.checking")}</p>;
    if (availability.state === "available") {
      return (
        <p className="text-sm font-medium text-payment">{t("owner.id.available", { id: form.shopId.trim().toLowerCase() })}</p>
      );
    }
    if (availability.state === "problem") {
      return <p className="text-sm font-medium text-credit">{t(shopIdReasonKey(availability.reason))}</p>;
    }
    return null;
  })();

  const errorFor = (field: string): string | null => (fieldError?.field === field ? t(fieldError.key) : null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (busy) return;
    setFieldError(null);
    setGeneralError(null);
    if (availability.state === "problem" || availability.state === "checking") {
      setGeneralError("owner.signup.fixIdFirst");
      return;
    }
    setBusy(true);
    try {
      const shopId = form.shopId.trim().toLowerCase();
      const reply = await signup({
        shop_id: shopId,
        shop_name: form.shopName,
        owner_name: form.ownerName,
        whatsapp_number: tenDigits(form.whatsapp),
        password: form.password,
        address: form.address,
        phone: form.phone,
      });
      setCreated({ codes: reply.recovery_codes, shopName: reply.shop.name, shopId: reply.shop.slug });
    } catch (error) {
      const key = ownerErrorKey(error);
      const field = ownerErrorField(error);
      if (field) setFieldError({ field, key });
      else setGeneralError(key);
      if (field === "shop_id") setAnswer({ id: form.shopId.trim().toLowerCase(), outcome: "problem", reason: "taken" });
    } finally {
      setBusy(false);
    }
  };

  // ----- Step 2: the recovery codes -----
  if (created) {
    return (
      <OwnerFrame wide>
        <h1 className="mt-4 text-[22px] font-semibold leading-tight">{t("recovery.title")}</h1>
        <div className="mt-3">
          <RecoveryCodes codes={created.codes} shopName={created.shopName} shopId={created.shopId} />
        </div>
        <label className="mt-5 flex min-h-11 cursor-pointer items-start gap-3 font-medium">
          <input type="checkbox" checked={saved} onChange={(event) => setSaved(event.target.checked)} className="mt-1 size-5 shrink-0 accent-action" />
          <span>{t("recovery.saved")}</span>
        </label>
        <button
          type="button"
          disabled={!saved}
          onClick={() => router.replace("/admin/products/")}
          className="mt-3 min-h-12 w-full rounded-md bg-brand px-4 font-semibold text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-60"
        >
          {t("recovery.continue")}
        </button>
      </OwnerFrame>
    );
  }

  // ----- Step 1: the form -----
  const idLink = form.shopId.trim() ? `/s/${form.shopId.trim().toLowerCase()}/` : "";
  return (
    <OwnerFrame wide>
      <form onSubmit={submit} noValidate>
        <h1 className="mt-4 text-[22px] font-semibold leading-tight">{t("owner.signup.title")}</h1>
        <p className="mb-5 mt-1 text-muted">{t("owner.signup.subtitle")}</p>

        <Field
          label={t("owner.shopId")}
          value={form.shopId}
          onChange={set("shopId")}
          placeholder={t("owner.shopIdPlaceholder")}
          autoComplete="off"
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          maxLength={40}
          required
          status={idStatus}
          error={errorFor("shop_id")}
          help={
            <>
              {t("owner.id.hint")}
              {idLink && (
                <>
                  <br />
                  {t("owner.id.link", { link: idLink })}
                </>
              )}
            </>
          }
        />
        <Field label={t("owner.signup.shopName")} value={form.shopName} onChange={set("shopName")} autoComplete="organization" maxLength={60} required error={errorFor("name")} />
        <Field label={t("owner.signup.ownerName")} value={form.ownerName} onChange={set("ownerName")} autoComplete="name" maxLength={60} required error={errorFor("owner_name")} />
        <Field
          label={t("owner.signup.whatsapp")}
          prefix="+91"
          type="tel"
          inputMode="numeric"
          value={form.whatsapp}
          onChange={set("whatsapp")}
          autoComplete="tel-national"
          required
          help={t("owner.signup.whatsappHint")}
          error={errorFor("whatsapp_number")}
        />
        <Field label={t("owner.signup.address")} value={form.address} onChange={set("address")} autoComplete="street-address" maxLength={200} error={errorFor("address")} />
        <Field label={t("owner.signup.phone")} type="tel" value={form.phone} onChange={set("phone")} maxLength={30} error={errorFor("phone")} />
        <Field
          label={t("owner.password")}
          secret
          value={form.password}
          onChange={set("password")}
          autoComplete="new-password"
          required
          help={t("owner.signup.passwordHint")}
          error={errorFor("password")}
        />

        {generalError && (
          <p role="alert" className="mb-4 rounded-md border border-credit/40 bg-credit-soft px-3 py-2 text-credit">
            {t(generalError)}
          </p>
        )}

        <button
          type="submit"
          disabled={busy}
          className="min-h-12 w-full rounded-md bg-brand px-4 font-semibold text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-60"
        >
          {busy ? t("owner.signup.submitting") : t("owner.signup.submit")}
        </button>

        <Link href="/owner/login/" className="mt-3 inline-flex min-h-11 items-center font-medium text-brand hover:underline">
          {t("owner.signup.haveShop")}
        </Link>
      </form>
    </OwnerFrame>
  );
}

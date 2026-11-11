"use client";

// RecoveryPanel.tsx
// Job of this file: the "Recovery codes" panel of the Settings page. It says how many unused codes
// are left. "Make new codes" asks for the password again (whoever holds the codes can take over the
// shop), makes 8 new codes (the old ones stop working) and shows them once, with Copy and Download.

import { useState, type FormEvent } from "react";
import { newRecoveryCodes } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import { ownerErrorKey } from "@/lib/owner-errors";
import Field from "./owner/Field";
import RecoveryCodes from "./owner/RecoveryCodes";
import { Panel } from "./ui";

export default function RecoveryPanel({
  shop,
  codesLeft,
  onNewCodes,
}: {
  shop: { slug: string; name: string };
  codesLeft: number;
  onNewCodes: (count: number) => void;
}) {
  const { t } = useI18n();
  const [asking, setAsking] = useState(false);
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Key | null>(null);
  const [codes, setCodes] = useState<string[] | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (busy || !password) return;
    setBusy(true);
    setError(null);
    try {
      const answer = await newRecoveryCodes(password);
      setCodes(answer.recovery_codes);
      onNewCodes(answer.recovery_codes.length);
      setAsking(false);
      setPassword("");
    } catch (problem) {
      setError(ownerErrorKey(problem));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Panel title={t("settings.codesPanel")}>
      <div className="max-w-xl">
        <p className="text-muted">{t("settings.codesHelp")}</p>
        <p className={`mt-2 font-semibold ${codesLeft === 0 ? "text-credit" : ""}`}>
          {codesLeft === 0 ? t("settings.codesNone") : t("settings.codesLeft", { count: codesLeft })}
        </p>

        {codes && (
          <div className="mt-4">
            <p role="status" className="mb-3 font-medium text-payment">
              {t("settings.newCodesDone")}
            </p>
            <RecoveryCodes codes={codes} shopName={shop.name} shopId={shop.slug} />
          </div>
        )}

        {!asking && (
          <button
            type="button"
            onClick={() => {
              setAsking(true);
              setCodes(null);
            }}
            className="mt-4 min-h-11 rounded-md border border-line-strong bg-surface px-4 font-semibold hover:border-brand hover:bg-brand-soft"
          >
            {t("settings.makeCodes")}
          </button>
        )}

        {asking && (
          <form onSubmit={submit} noValidate className="mt-4">
            <p className="mb-3 text-muted">{t("settings.makeCodesHelp")}</p>
            <Field
              label={t("owner.password")}
              secret
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              error={error ? t(error) : null}
            />
            <div className="flex flex-wrap gap-2">
              <button
                type="submit"
                disabled={busy || !password}
                className="min-h-12 rounded-md bg-brand px-5 font-semibold text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-60"
              >
                {t("settings.makeCodesConfirm")}
              </button>
              <button
                type="button"
                onClick={() => {
                  setAsking(false);
                  setPassword("");
                  setError(null);
                }}
                className="min-h-12 rounded-md border border-line-strong bg-surface px-5 font-semibold hover:bg-subtle"
              >
                {t("settings.cancel")}
              </button>
            </div>
          </form>
        )}
      </div>
    </Panel>
  );
}

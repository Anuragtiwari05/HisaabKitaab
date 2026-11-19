"use client";

// setup/SetupWizard.tsx
// Job of this file: the 3 step setup guide for a new shop (/admin/setup). A new owner lands here after
// sign up and the recovery codes; it can be opened again from the Products page while the shop has
// no products. "Skip setup" (always visible) goes to the dashboard.
//   Step 1  create categories     (CategoryStep)
//   Step 2  add products          (ProductStep: name, price, unit, photo, stock stepper)
//   Step 3  share the shop        (ShareStep: link, QR code, "Go to dashboard")
// It uses only the owner's own endpoints (the shop comes from the login cookie): the catalogue to
// start from, then the category and product endpoints.
// The page is already inside AdminShell, which checks the login.

import Link from "next/link";
import { useState } from "react";
import { checkSession, getAdminCatalogue } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { AdminProduct } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";
import { PageContainer } from "../layout";
import { Card, ErrorBox, ListSkeleton, PageTitle } from "../ui";
import CategoryStep, { type SetupCategory } from "./CategoryStep";
import ProductStep from "./ProductStep";
import ShareStep from "./ShareStep";

type Step = 1 | 2 | 3;

/** What the guide starts from: the categories the shop already has, and the shop's own Shop ID. */
async function loadStart(): Promise<{ categories: SetupCategory[]; slug: string }> {
  const [catalogue, session] = await Promise.all([getAdminCatalogue(), checkSession()]);
  return { categories: catalogue.map((category) => ({ id: category.id, name: category.name })), slug: session.shop.slug };
}

function Guide({ start }: { start: { categories: SetupCategory[]; slug: string } }) {
  const { t } = useI18n();
  const [step, setStep] = useState<Step>(1);
  const [categories, setCategories] = useState<SetupCategory[]>(start.categories);
  const [added, setAdded] = useState<AdminProduct[]>([]);

  return (
    <PageContainer size="form">
      <PageTitle
        title={t("setup.title")}
        action={
          <Link href="/admin/dashboard/" className="inline-flex min-h-11 shrink-0 items-center font-medium text-muted hover:text-ink hover:underline">
            {t("setup.skip")}
          </Link>
        }
      />

      <div className="mb-6">
        <p className="mb-1 text-sm font-semibold text-muted" role="status">
          {t("setup.stepOf", { step })}
        </p>
        <div className="flex gap-1.5" aria-hidden="true">
          {[1, 2, 3].map((number) => (
            <span key={number} className={`h-2 flex-1 rounded-full ${number <= step ? "bg-brand" : "bg-line"}`} />
          ))}
        </div>
      </div>

      <Card flush bodyClassName="p-6">
        {step === 1 && <CategoryStep categories={categories} onAdded={(category) => setCategories((list) => [...list, category])} onNext={() => setStep(2)} />}
        {step === 2 && (
          <ProductStep
            categories={categories}
            added={added}
            onAdded={(product) => setAdded((list) => [...list, product])}
            onChanged={(id, changes) => setAdded((list) => list.map((product) => (product.id === id ? { ...product, ...changes } : product)))}
            onNext={() => setStep(3)}
            onBack={() => setStep(1)}
          />
        )}
        {step === 3 && <ShareStep slug={start.slug} onBack={() => setStep(2)} />}
      </Card>
    </PageContainer>
  );
}

export default function SetupWizard() {
  const { data, error, loading, reload } = useAsync(loadStart);
  return (
    <>
      {loading && !data && (
        <PageContainer size="form">
          <ListSkeleton rows={3} />
        </PageContainer>
      )}
      {error !== undefined && !data && (
        <PageContainer size="form">
          <ErrorBox error={error} onRetry={reload} />
        </PageContainer>
      )}
      {data && <Guide start={data} />}
    </>
  );
}

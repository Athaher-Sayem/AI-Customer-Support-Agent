import { useState, type FormEvent } from "react";
import type { WidgetLanguage } from "../config";
import { t } from "../i18n";

export const BD_PHONE_RE = /^(?:\+?88)?01[3-9]\d{8}$/;

export function normalizePhone(value: string): string {
  return value.replace(/[\s-]/g, "");
}

export function buildVerificationMessage(orderRef: string, phone: string): string {
  return `Order ${orderRef.trim()}, phone ${normalizePhone(phone)}`;
}

export default function VerificationForm({
  orderRef: initialOrderRef = "",
  language,
  sending,
  onSubmit,
}: {
  orderRef?: string;
  language: WidgetLanguage;
  sending: boolean;
  onSubmit: (text: string) => void;
}) {
  const [orderRef, setOrderRef] = useState(initialOrderRef);
  const [phone, setPhone] = useState("");
  const [errors, setErrors] = useState<{ order?: string; phone?: string }>({});

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const next: { order?: string; phone?: string } = {};
    if (!orderRef.trim()) next.order = t("orderNumberRequired", language);
    if (!BD_PHONE_RE.test(normalizePhone(phone))) next.phone = t("phoneInvalid", language);
    setErrors(next);
    if (next.order || next.phone) return;
    onSubmit(buildVerificationMessage(orderRef, phone));
  };

  return (
    <form className="asc-verify" onSubmit={submit} noValidate>
      <p className="asc-card-title" style={{ margin: 0 }}>
        {t("verifyTitle", language)}
      </p>
      <p className="asc-product-meta" style={{ margin: 0 }}>
        {t("verifyHint", language)}
      </p>
      <label className="asc-field">
        {t("orderNumber", language)}
        <input
          value={orderRef}
          autoComplete="off"
          onChange={(event) => setOrderRef(event.target.value)}
          aria-invalid={errors.order ? true : undefined}
        />
      </label>
      {errors.order ? (
        <p className="asc-error" role="alert">
          {errors.order}
        </p>
      ) : null}
      <label className="asc-field">
        {t("phone", language)}
        <input
          value={phone}
          inputMode="tel"
          autoComplete="tel"
          placeholder="01XXXXXXXXX"
          onChange={(event) => setPhone(event.target.value)}
          aria-invalid={errors.phone ? true : undefined}
        />
      </label>
      {errors.phone ? (
        <p className="asc-error" role="alert">
          {errors.phone}
        </p>
      ) : null}
      <button className="asc-btn" type="submit" disabled={sending}>
        {sending ? t("verifying", language) : t("verifySubmit", language)}
      </button>
    </form>
  );
}

import { useState, type FormEvent } from "react";
import { z } from "zod";

import { useI18n } from "../lib/i18n";

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ??
  (import.meta.env.DEV ? "http://localhost:8001" : "");

const PHONE_RE = /^(?:\+?88)?01[3-9]\d{8}$/;

type FieldErrors = Partial<Record<"name" | "business_name" | "phone" | "email", string>>;
type TextField = "name" | "business_name" | "phone" | "email";

export default function LeadForm() {
  const { content, lang } = useI18n();
  const t = content.demo;
  const [values, setValues] = useState({
    name: "",
    business_name: "",
    phone: "",
    email: "",
    message: "",
  });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [status, setStatus] = useState<"idle" | "submitting" | "success" | "rate" | "error">("idle");

  const buildSchema = () =>
    z.object({
      name: z.string().trim().min(1, t.errors.name),
      business_name: z.string().trim().min(1, t.errors.business),
      phone: z
        .string()
        .transform((value) => value.replace(/[\s-]/g, ""))
        .refine((value) => PHONE_RE.test(value), t.errors.phone),
      email: z.string().trim().email(t.errors.email),
      message: z.string().max(1000).optional(),
    });

  const validate = () => {
    const schema = buildSchema();
    const result = schema.safeParse(values);
    if (result.success) {
      setErrors({});
      return true;
    }
    const next: FieldErrors = {};
    for (const issue of result.error.issues) {
      const key = issue.path[0] as keyof FieldErrors;
      if (key && !next[key]) next[key] = issue.message;
    }
    setErrors(next);
    return false;
  };

  const submitPayload = async (payload: Record<string, string>) => {
    setStatus("submitting");
    try {
      const response = await fetch(`${API_BASE}/api/v1/public/leads/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (response.status === 201) {
        setStatus("success");
        setValues({ name: "", business_name: "", phone: "", email: "", message: "" });
        return;
      }
      setStatus(response.status === 429 ? "rate" : "error");
    } catch {
      setStatus("error");
    }
  };

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (!validate()) return;
    const payload = {
      name: values.name.trim(),
      business_name: values.business_name.trim(),
      phone: values.phone.replace(/[\s-]/g, ""),
      email: values.email.trim(),
      message: values.message.trim(),
      language: lang,
      website: "",
    };
    void submitPayload(payload);
  };

  const retry = () => {
    const payload = {
      name: values.name.trim(),
      business_name: values.business_name.trim(),
      phone: values.phone.replace(/[\s-]/g, ""),
      email: values.email.trim(),
      message: values.message.trim(),
      language: lang,
      website: "",
    };
    void submitPayload(payload);
  };

  const field = (name: TextField, label: string, type = "text", autoComplete?: string) => (
    <div>
      <label htmlFor={`lead-${name}`} className="mb-1 block text-sm font-medium text-ink">
        {label}
      </label>
      <input
        id={`lead-${name}`}
        name={name}
        type={type}
        autoComplete={autoComplete}
        value={values[name]}
        aria-invalid={errors[name] ? true : undefined}
        aria-describedby={errors[name] ? `lead-${name}-error` : undefined}
        onChange={(event) => setValues((previous) => ({ ...previous, [name]: event.target.value }))}
        className="min-h-11 w-full rounded-control border border-line-strong bg-surface px-3 py-2 text-base text-ink transition-colors duration-fast hover:border-ink-muted focus:border-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-canvas"
      />
      {errors[name] ? (
        <p id={`lead-${name}-error`} role="alert" className="mt-1 text-sm text-danger">
          {errors[name]}
        </p>
      ) : null}
    </div>
  );

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        {field("name", t.name, "text", "name")}
        {field("business_name", t.business, "text", "organization")}
        {field("phone", t.phone, "tel", "tel")}
        {field("email", t.email, "email", "email")}
      </div>
      <div>
        <label htmlFor="lead-message" className="mb-1 block text-sm font-medium text-ink">
          {t.message}
        </label>
        <textarea
          id="lead-message"
          name="message"
          rows={4}
          value={values.message}
          placeholder={t.messagePlaceholder}
          onChange={(event) => setValues((previous) => ({ ...previous, message: event.target.value }))}
          className="min-h-24 w-full rounded-control border border-line-strong bg-surface px-3 py-2 text-base text-ink transition-colors duration-fast hover:border-ink-muted focus:border-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-canvas"
        />
      </div>
      <div aria-hidden="true" className="hidden">
        <label htmlFor="lead-website">Website</label>
        <input id="lead-website" name="website" tabIndex={-1} autoComplete="off" defaultValue="" />
      </div>
      <button
        type="submit"
        disabled={status === "submitting"}
        className="inline-flex min-h-12 items-center justify-center rounded-control bg-ink px-6 text-base font-semibold text-canvas transition-colors duration-fast hover:bg-primary disabled:opacity-50"
      >
        {status === "submitting" ? t.submitting : t.submit}
      </button>
      {status === "success" ? (
        <p role="status" className="rounded-control border-l-2 border-success bg-success-soft px-4 py-3 text-sm font-medium text-success">
          {t.success}
        </p>
      ) : null}
      {status === "rate" || status === "error" ? (
        <div role="alert" className="rounded-control border-l-2 border-danger bg-danger-soft px-4 py-3 text-sm text-ink">
          <p>{status === "rate" ? t.rateLimited : t.error}</p>
          <button
            type="button"
            onClick={retry}
            className="mt-2 min-h-11 rounded-control border border-line-strong px-4 text-sm font-medium"
          >
            {t.retry}
          </button>
        </div>
      ) : null}
    </form>
  );
}

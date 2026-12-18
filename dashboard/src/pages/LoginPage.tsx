import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { z } from "zod";
import { Button, Card, Input, Label } from "@asc/design";
import { useAuth } from "@/lib/auth";
import { ApiError } from "@/lib/api";

const schema = z.object({
  email: z.string().trim().email("invalidEmail"),
  password: z.string().min(1, "passwordRequired"),
});

export default function LoginPage() {
  const { t } = useTranslation();
  const { login, user } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<{ email?: string; password?: string; form?: string }>({});
  const [submitting, setSubmitting] = useState(false);

  if (user) {
    return <Navigate to="/" replace />;
  }

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const parsed = schema.safeParse({ email, password });
    if (!parsed.success) {
      const next: { email?: string; password?: string } = {};
      for (const issue of parsed.error.issues) {
        const key = issue.path[0] as "email" | "password";
        next[key] = t(issue.message);
      }
      setErrors(next);
      return;
    }
    setErrors({});
    setSubmitting(true);
    try {
      await login(parsed.data.email, parsed.data.password);
      navigate("/", { replace: true });
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        setErrors({ form: t("loginFailed") });
      } else {
        setErrors({ form: t("loginFailed") });
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="grid min-h-screen bg-canvas lg:grid-cols-[1.05fr_0.95fr]">
      <section className="relative hidden flex-col justify-between overflow-hidden bg-ink p-12 text-canvas lg:flex">
        <div className="paper-dots absolute inset-0 opacity-60" aria-hidden="true" />
        <div className="relative flex items-center gap-3">
          <span className="relative flex h-9 w-9 items-center justify-center rounded-control bg-canvas font-display text-lg font-extrabold leading-none text-ink">
            A
            <span className="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-xs bg-accent" />
          </span>
          <span className="font-display text-lg font-semibold tracking-tight">{t("appName")}</span>
        </div>
        <div className="relative max-w-lg">
          <div className="mb-6 h-1 w-16 bg-accent" aria-hidden="true" />
          <p className="font-display text-5xl font-bold leading-[1.05] tracking-[-0.04em]">
            {t("onboardingTitle")}
          </p>
          <p className="mt-5 max-w-md text-base leading-relaxed text-canvas opacity-75">
            {t("connectionsSubtitle")}
          </p>
        </div>
        <p className="relative font-mono text-[11px] tracking-wide text-canvas opacity-60">
          EN · বাংলা · BANGLISH
        </p>
      </section>

      <section className="flex items-center justify-center px-4 py-10 sm:px-8">
        <div className="w-full max-w-md">
          <div className="mb-8 lg:hidden">
            <span className="relative flex h-9 w-9 items-center justify-center rounded-control bg-ink font-display text-lg font-extrabold text-canvas">
              A
              <span className="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-xs bg-accent" />
            </span>
          </div>
          <p className="font-mono text-[11px] font-medium text-ink-muted">{t("appName")}</p>
          <h1 className="mt-2 font-display text-3xl font-bold leading-tight tracking-[-0.03em] text-ink">
            {t("signInCta")}
          </h1>
          <Card className="mt-6 p-6 shadow-elev2 sm:p-7">
            <form onSubmit={onSubmit} noValidate className="space-y-4">
              <div>
                <Label htmlFor="login-email">{t("email")}</Label>
                <Input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  aria-invalid={errors.email ? "true" : undefined}
                  aria-describedby={errors.email ? "login-email-error" : undefined}
                />
                {errors.email ? (
                  <p id="login-email-error" role="alert" className="mt-1.5 text-sm text-danger">
                    {errors.email}
                  </p>
                ) : null}
              </div>
              <div>
                <Label htmlFor="login-password">{t("password")}</Label>
                <Input
                  id="login-password"
                  type="password"
                  autoComplete="current-password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  aria-invalid={errors.password ? "true" : undefined}
                  aria-describedby={errors.password ? "login-password-error" : undefined}
                />
                {errors.password ? (
                  <p id="login-password-error" role="alert" className="mt-1.5 text-sm text-danger">
                    {errors.password}
                  </p>
                ) : null}
              </div>
              {errors.form ? (
                <p role="alert" className="rounded-control border-l-2 border-danger bg-danger-soft px-3 py-2.5 text-sm text-ink">
                  {errors.form}
                </p>
              ) : null}
              <Button type="submit" className="w-full" loading={submitting}>
                {submitting ? t("signingIn") : t("signInCta")}
              </Button>
            </form>
          </Card>
        </div>
      </section>
    </main>
  );
}

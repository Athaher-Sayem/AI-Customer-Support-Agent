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
      // keep the form usable and show a localized message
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
    <main className="flex min-h-screen items-center justify-center bg-canvas p-4">
      <Card className="w-full max-w-md shadow-elev2">
        <div className="mb-6">
          <p className="text-sm font-medium text-primary">{t("appName")}</p>
          <h1 className="mt-1 text-2xl font-semibold text-ink">{t("signInCta")}</h1>
        </div>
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
              <p id="login-email-error" role="alert" className="mt-1 text-sm text-danger">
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
              <p id="login-password-error" role="alert" className="mt-1 text-sm text-danger">
                {errors.password}
              </p>
            ) : null}
          </div>
          {errors.form ? (
            <p role="alert" className="rounded-control border border-danger bg-surface p-3 text-sm text-danger">
              {errors.form}
            </p>
          ) : null}
          <Button type="submit" className="w-full" loading={submitting}>
            {submitting ? t("signingIn") : t("signInCta")}
          </Button>
        </form>
      </Card>
    </main>
  );
}

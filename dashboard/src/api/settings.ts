import { apiFetch } from "@/lib/api";
import { getStoredBusinessId } from "@/lib/business";

export type WidgetSettings = {
  brand_color: string;
  logo_url: string;
  widget_greeting_en: string;
  widget_greeting_bn: string;
  quick_replies: { en: string[]; bn: string[] };
  launcher_position: "right" | "left";
  launcher_shape: "circle" | "rounded" | "square";
  powered_by: boolean;
};

export type BusinessSettings = {
  name: string;
  name_bn: string;
  escalation_email: string;
  business_hours: { days?: number[]; open?: string; close?: string } | Record<string, never>;
  supported_languages: string[];
  default_language: "en" | "bn";
  timezone: string;
};

export type WidgetKeyRow = {
  id: number;
  name: string;
  public_key: string;
  is_active: boolean;
  allowed_domains: string[];
  created_at: string;
};

function biz() {
  return getStoredBusinessId();
}

export function getWidgetSettings() {
  return apiFetch<WidgetSettings>("/api/v1/dashboard/settings/widget/", { businessId: biz() });
}

export function patchWidgetSettings(payload: Partial<WidgetSettings>) {
  return apiFetch<WidgetSettings>("/api/v1/dashboard/settings/widget/", {
    method: "PATCH",
    body: payload,
    businessId: biz(),
  });
}

export function uploadLogo(file: File) {
  const formData = new FormData();
  formData.append("logo", file);
  return apiFetch<{ logo_url: string }>("/api/v1/dashboard/settings/logo/", {
    method: "POST",
    formData,
    businessId: biz(),
  });
}

export function getBusinessSettings() {
  return apiFetch<BusinessSettings>("/api/v1/dashboard/settings/business/", { businessId: biz() });
}

export function patchBusinessSettings(payload: Partial<BusinessSettings>) {
  return apiFetch<BusinessSettings>("/api/v1/dashboard/settings/business/", {
    method: "PATCH",
    body: payload,
    businessId: biz(),
  });
}

export function listWidgetKeys() {
  return apiFetch<WidgetKeyRow[]>("/api/v1/dashboard/settings/widget-keys/", {
    businessId: biz(),
  });
}

export function updateWidgetKeyDomains(id: number, allowed_domains: string[]) {
  return apiFetch<WidgetKeyRow>(`/api/v1/dashboard/settings/widget-keys/${id}/`, {
    method: "PATCH",
    body: { allowed_domains },
    businessId: biz(),
  });
}

export function rotateWidgetKey(id: number) {
  return apiFetch<WidgetKeyRow>(`/api/v1/dashboard/settings/widget-keys/${id}/rotate/`, {
    method: "POST",
    businessId: biz(),
  });
}

export function markEmbedCopied() {
  return apiFetch<{ onboarding_meta: Record<string, unknown> }>(
    "/api/v1/dashboard/onboarding/actions/",
    { method: "POST", body: { action: "embed_copied" }, businessId: biz() },
  );
}

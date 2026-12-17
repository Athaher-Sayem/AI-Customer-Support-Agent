export type WidgetLanguage = "en" | "bn";

export type WidgetConfig = {
  business: { name: string; logo_url: string };
  brand_color: string;
  greeting: Record<WidgetLanguage, string>;
  quick_replies: Record<WidgetLanguage, string[]>;
  suggested_questions: Record<WidgetLanguage, string[]>;
  default_language: WidgetLanguage;
  supported_languages: WidgetLanguage[];
  launcher_position: "right" | "left";
  launcher_shape: "circle" | "rounded" | "square";
  powered_by: boolean;
  is_open: boolean;
  outside_hours_message: Record<WidgetLanguage, string>;
  poll_interval_seconds: number;
};

export const DEFAULT_CONFIG: WidgetConfig = {
  business: { name: "Support", logo_url: "" },
  brand_color: "",
  greeting: {
    en: "Hi! How can I help you today?",
    bn: "আসসালামু আলাইকুম! কীভাবে সাহায্য করতে পারি?",
  },
  quick_replies: {
    en: ["Where is my order?", "What is your return policy?", "Do you deliver nationwide?"],
    bn: ["আমার অর্ডার কোথায়?", "রিটার্ন নীতি কী?", "সারা দেশে ডেলিভারি দেন?"],
  },
  suggested_questions: {
    en: ["Where is my order?", "What is your return policy?", "Do you deliver nationwide?"],
    bn: ["আমার অর্ডার কোথায়?", "রিটার্ন নীতি কী?", "সারা দেশে ডেলিভারি দেন?"],
  },
  default_language: "en",
  supported_languages: ["en", "bn"],
  launcher_position: "right",
  launcher_shape: "circle",
  powered_by: true,
  is_open: true,
  outside_hours_message: {
    en: "We're outside business hours right now. Leave a message and we'll reply on the next business day.",
    bn: "এখন আমাদের অফিস সময়ের বাইরে। একটি বার্তা দিন, পরের কর্মদিবসে উত্তর দেব।",
  },
  poll_interval_seconds: 3,
};

function languageMap(raw: unknown, fallback: Record<WidgetLanguage, string>) {
  const source = raw && typeof raw === "object" ? (raw as Record<string, unknown>) : {};
  const en = typeof source.en === "string" && source.en.trim() ? source.en : fallback.en;
  const bn = typeof source.bn === "string" && source.bn.trim() ? source.bn : fallback.bn;
  return { en, bn };
}

function listMap(raw: unknown, fallback: Record<WidgetLanguage, string[]>) {
  const source = raw && typeof raw === "object" ? (raw as Record<string, unknown>) : {};
  const pick = (lang: WidgetLanguage) => {
    const value = source[lang];
    if (!Array.isArray(value)) return [...fallback[lang]];
    const items = value.filter((item): item is string => typeof item === "string" && item.trim() !== "");
    return items.length ? items.slice(0, 6) : [...fallback[lang]];
  };
  return { en: pick("en"), bn: pick("bn") };
}

export function normalizeConfig(raw: Partial<WidgetConfig> | null | undefined): WidgetConfig {
  const data = (raw ?? {}) as Partial<WidgetConfig>;
  const business =
    data.business && typeof data.business === "object"
      ? {
          name: typeof data.business.name === "string" ? data.business.name : DEFAULT_CONFIG.business.name,
          logo_url:
            typeof data.business.logo_url === "string" ? data.business.logo_url : "",
        }
      : { ...DEFAULT_CONFIG.business };
  const languages = Array.isArray(data.supported_languages)
    ? data.supported_languages.filter((lang): lang is WidgetLanguage => lang === "en" || lang === "bn")
    : [];
  const supported = languages.length ? languages : [...DEFAULT_CONFIG.supported_languages];
  const defaultLanguage: WidgetLanguage =
    data.default_language === "bn" || data.default_language === "en"
      ? data.default_language
      : "en";
  const quickReplies = listMap(data.quick_replies, DEFAULT_CONFIG.quick_replies);
  return {
    business,
    brand_color: typeof data.brand_color === "string" ? data.brand_color : "",
    greeting: languageMap(data.greeting, DEFAULT_CONFIG.greeting),
    quick_replies: quickReplies,
    suggested_questions: listMap(data.suggested_questions, quickReplies),
    default_language: defaultLanguage,
    supported_languages: supported,
    launcher_position: data.launcher_position === "left" ? "left" : "right",
    launcher_shape:
      data.launcher_shape === "rounded" || data.launcher_shape === "square"
        ? data.launcher_shape
        : "circle",
    powered_by: data.powered_by !== false,
    is_open: data.is_open !== false,
    outside_hours_message: languageMap(
      data.outside_hours_message,
      DEFAULT_CONFIG.outside_hours_message,
    ),
    poll_interval_seconds:
      typeof data.poll_interval_seconds === "number" && data.poll_interval_seconds >= 1
        ? Math.min(data.poll_interval_seconds, 30)
        : DEFAULT_CONFIG.poll_interval_seconds,
  };
}

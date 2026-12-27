import type { Content } from "../content/en";
import { FAQ_BN, FAQ_EN } from "../content/faq";
import type { Lang } from "./i18n";

export function siteUrl(): string {
  const configured = (import.meta.env.VITE_SITE_URL as string | undefined) || "";
  if (configured) return configured.replace(/\/+$/, "");
  if (typeof window !== "undefined") return window.location.origin;
  return "http://localhost:4174";
}

function setMeta(selector: string, attrs: Record<string, string>) {
  let element = document.head.querySelector<HTMLMetaElement>(selector);
  if (!element) {
    element = document.createElement("meta");
    document.head.appendChild(element);
  }
  for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, value);
}

export function seoPayload(lang: Lang, content: Content) {
  const base = siteUrl();
  const canonical = lang === "bn" ? `${base}/?lang=bn` : `${base}/`;
  const faq = lang === "bn" ? FAQ_BN : FAQ_EN;
  return {
    title: content.metaTitle,
    description: content.metaDescription,
    canonical,
    alternates: [
      { hreflang: "en", href: `${base}/` },
      { hreflang: "bn", href: `${base}/?lang=bn` },
      { hreflang: "x-default", href: `${base}/` },
    ],
    ogLocale: lang === "bn" ? "bn_BD" : "en_US",
    jsonLd: {
      "@context": "https://schema.org",
      "@graph": [
        {
          "@type": "SoftwareApplication",
          name: "AI Customer Support Agent",
          applicationCategory: "BusinessApplication",
          operatingSystem: "Web",
          description: content.metaDescription,
          offers: { "@type": "Offer", priceCurrency: "BDT", price: "1490" },
        },
        {
          "@type": "FAQPage",
          mainEntity: faq.map((item) => ({
            "@type": "Question",
            name: item.question,
            acceptedAnswer: { "@type": "Answer", text: item.answer },
          })),
        },
      ],
    },
  };
}

export function applySeo(lang: Lang, content: Content) {
  const payload = seoPayload(lang, content);
  document.title = payload.title;
  setMeta('meta[name="description"]', { name: "description", content: payload.description });
  let canonical = document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]');
  if (!canonical) {
    canonical = document.createElement("link");
    canonical.rel = "canonical";
    document.head.appendChild(canonical);
  }
  canonical.href = payload.canonical;
  for (const alternate of payload.alternates) {
    let link = document.head.querySelector<HTMLLinkElement>(`link[hreflang="${alternate.hreflang}"]`);
    if (!link) {
      link = document.createElement("link");
      link.rel = "alternate";
      link.hreflang = alternate.hreflang;
      document.head.appendChild(link);
    }
    link.href = alternate.href;
  }
  setMeta('meta[property="og:title"]', { property: "og:title", content: payload.title });
  setMeta('meta[property="og:description"]', { property: "og:description", content: payload.description });
  setMeta('meta[property="og:type"]', { property: "og:type", content: "website" });
  setMeta('meta[property="og:url"]', { property: "og:url", content: payload.canonical });
  setMeta('meta[property="og:image"]', { property: "og:image", content: `${siteUrl()}/og-image.png` });
  setMeta('meta[property="og:locale"]', { property: "og:locale", content: payload.ogLocale });
  setMeta('meta[name="twitter:card"]', { name: "twitter:card", content: "summary_large_image" });
  setMeta('meta[name="twitter:title"]', { name: "twitter:title", content: payload.title });
  setMeta('meta[name="twitter:description"]', {
    name: "twitter:description",
    content: payload.description,
  });
  setMeta('meta[name="twitter:image"]', { name: "twitter:image", content: `${siteUrl()}/og-image.png` });
  document.head.querySelectorAll('script[data-asc-jsonld="true"]').forEach((node) => node.remove());
  const script = document.createElement("script");
  script.type = "application/ld+json";
  script.dataset.ascJsonld = "true";
  script.textContent = JSON.stringify(payload.jsonLd);
  document.head.appendChild(script);
}

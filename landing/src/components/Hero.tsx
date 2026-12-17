import { useEffect, useRef } from "react";
import { ShieldCheck } from "lucide-react";

import { DEMO_PRODUCTS } from "../content/demo";
import { useI18n } from "../lib/i18n";
import DemoChatBubble from "./DemoChatBubble";
import StorefrontFrame from "./StorefrontFrame";

const WIDGET_URL = (import.meta.env.VITE_WIDGET_URL as string | undefined) || "/widget.js";
const WIDGET_KEY = (import.meta.env.VITE_WIDGET_KEY as string | undefined) || "";
const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? (import.meta.env.DEV ? "http://localhost:8001" : "");

export default function Hero() {
  const { content, lang } = useI18n();
  const slotRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!WIDGET_KEY) return;
    const slot = slotRef.current;
    if (!slot) return;
    const script = document.createElement("script");
    script.src = WIDGET_URL;
    script.async = true;
    script.dataset.key = WIDGET_KEY;
    script.dataset.demo = "order-bn";
    script.dataset.inline = "true";
    script.dataset.apiBase = API_BASE;
    slot.appendChild(script);
    return () => {
      script.remove();
      document.getElementById("asc-widget-host")?.remove();
    };
  }, []);

  const storeName = content.hero.storeName;

  return (
    <section id="top" className="mx-auto max-w-6xl px-4 pb-12 pt-10 lg:pt-14">
      <div className="grid items-center gap-10 lg:grid-cols-[1.02fr_0.98fr]">
        <div>
          <p className="mb-3 inline-flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1 text-xs font-semibold text-primary">
            <ShieldCheck aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
            {lang === "bn" ? "বাংলা · English · Banglish" : "Bangla · English · Banglish"}
          </p>
          <h1 className="text-4xl font-bold leading-tight tracking-tight text-ink md:text-hero">
            {content.hero.h1}
          </h1>
          <p className="mt-5 max-w-xl text-md leading-relaxed text-ink-muted">{content.hero.sub}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <a
              href="#book-demo"
              className="inline-flex min-h-11 items-center rounded-control bg-primary px-5 text-base font-semibold text-primary-ink"
            >
              {content.hero.primaryCta}
            </a>
            <a
              href="#pricing"
              className="inline-flex min-h-11 items-center rounded-control border border-ink-muted bg-surface px-5 text-base font-medium text-ink hover:bg-primary-soft"
            >
              {content.hero.secondaryCta}
            </a>
          </div>
        </div>

        <div className="motion-safe:animate-fade-in">
          <StorefrontFrame url={content.hero.storeUrl} storeName={storeName}>
            <div className="grid gap-0 sm:grid-cols-[0.95fr_1.05fr]">
              <div className="border-b border-line p-4 sm:border-b-0 sm:border-r">
                <div className="flex items-center justify-between text-xs text-ink-muted">
                  <span className="font-semibold text-ink">{storeName}</span>
                  <span>{lang === "bn" ? "নতুন সংগ্রহ" : "New arrivals"}</span>
                </div>
                <div className="mt-3 grid grid-cols-2 gap-2">
                  {DEMO_PRODUCTS.map((product) => (
                    <div key={product.nameEn} className={`rounded-card border border-line p-2 ${product.tint}`}>
                      <div aria-hidden="true" className="mb-2 h-14 rounded-control border border-line bg-surface" />
                      <p className="truncate text-xs font-semibold text-ink">
                        {lang === "bn" ? product.nameBn : product.nameEn}
                      </p>
                      <p className="nums text-xs text-ink-muted">{product.price}</p>
                    </div>
                  ))}
                </div>
              </div>
              <div className="relative min-h-[360px] bg-canvas p-3">
                <p className="mb-2 text-xs font-semibold text-ink-muted">{content.hero.demoLabel}</p>
                <div ref={slotRef} className="relative h-[320px]">
                  {!WIDGET_KEY ? (
                    <div className="flex h-full flex-col gap-2 overflow-hidden rounded-overlay border border-line bg-surface p-3">
                      <DemoChatBubble role="customer" lang="bn">
                        আমার অর্ডার কোথায়? অর্ডার নম্বর ORD-2026-000101
                      </DemoChatBubble>
                      <DemoChatBubble role="bot" lang="bn">
                        আপনার অর্ডারটি ডেলিভারি সম্পন্ন হয়েছে। নিচে সর্বশেষ অবস্থা দেখুন।
                      </DemoChatBubble>
                      <div className="rounded-card border border-line bg-surface p-2 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-ink">অর্ডারের অবস্থা</span>
                          <span className="rounded-full bg-primary-soft px-2 py-0.5 font-semibold text-primary">
                            ডেলিভারি সম্পন্ন
                          </span>
                        </div>
                        <div className="nums mt-1 flex justify-between text-ink-muted">
                          <span>অর্ডার নম্বর</span>
                          <strong className="text-ink">ORD-2026-000101</strong>
                        </div>
                      </div>
                    </div>
                  ) : null}
                </div>
              </div>
            </div>
          </StorefrontFrame>
        </div>
      </div>
    </section>
  );
}

import { useEffect, useRef } from "react";

import { DEMO_PRODUCTS } from "../content/demo";
import { useI18n } from "../lib/i18n";
import DemoChatBubble from "./DemoChatBubble";
import StorefrontFrame from "./StorefrontFrame";

const WIDGET_URL = (import.meta.env.VITE_WIDGET_URL as string | undefined) || "/widget.js";
const WIDGET_KEY = (import.meta.env.VITE_WIDGET_KEY as string | undefined) || "";
const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ??
  (import.meta.env.DEV ? "http://localhost:8001" : "");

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
    <section id="top" className="mx-auto max-w-6xl px-5 pb-16 pt-12 sm:px-6 lg:pb-24 lg:pt-20">
      <div className="grid items-center gap-12 lg:grid-cols-[1.02fr_0.98fr] lg:gap-14">
        <div className="motion-safe:animate-rise-in">
          <p className="flex items-center gap-2 font-mono text-[11px] tracking-[0.02em] text-ink-muted">
            <span className="h-px w-6 bg-accent" aria-hidden="true" />
            Bangla · English · Banglish
          </p>
          <h1 className="mt-5 text-4xl font-extrabold leading-[1.03] tracking-[-0.04em] text-ink md:text-5xl lg:text-hero">
            {content.hero.h1}
          </h1>
          <p className="mt-6 max-w-xl text-base leading-relaxed text-ink-muted md:text-lg">
            {content.hero.sub}
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-3">
            <a
              href="#book-demo"
              className="inline-flex min-h-12 items-center rounded-control bg-ink px-6 text-sm font-semibold text-canvas transition-colors duration-fast hover:bg-primary"
            >
              {content.hero.primaryCta}
            </a>
            <a
              href="#pricing"
              className="inline-flex min-h-11 items-center border-b border-ink pb-0.5 text-sm font-medium text-ink transition-colors duration-fast hover:border-primary hover:text-primary"
            >
              {content.hero.secondaryCta}
            </a>
          </div>
        </div>

        <div className="relative motion-safe:animate-rise-in">
          <div
            aria-hidden="true"
            className="absolute -inset-x-4 -bottom-5 -top-4 -z-10 rounded-overlay border border-line bg-sunken sm:-inset-x-6"
          />
          <StorefrontFrame url={content.hero.storeUrl} storeName={storeName}>
            <div className="border-b border-line bg-surface p-4 sm:p-5">
              <div className="flex items-center justify-between gap-3 text-xs">
                <span className="font-display text-sm font-semibold text-ink">{storeName}</span>
                <span className="font-mono text-[10px] text-ink-muted">
                  {lang === "bn" ? "নতুন সংগ্রহ" : "New arrivals"}
                </span>
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
                {DEMO_PRODUCTS.map((product) => (
                  <div key={product.nameEn} className="min-w-0 rounded-control border border-line bg-surface p-2">
                    <div
                      aria-hidden="true"
                      className={`mb-2 flex h-14 items-center justify-center rounded-xs border border-line font-display text-xl font-bold text-ink ${product.tint}`}
                    >
                      {product.nameEn.charAt(0)}
                    </div>
                    <p className="truncate text-[11px] font-medium leading-tight text-ink">
                      {lang === "bn" ? product.nameBn : product.nameEn}
                    </p>
                    <p className="nums mt-1 font-mono text-[10px] leading-none text-ink-muted">{product.price}</p>
                  </div>
                ))}
              </div>
            </div>
            <div className="bg-canvas p-3 sm:p-4">
              <div className="mb-2 flex items-center justify-between gap-2">
                <p className="font-mono text-[10px] text-ink-muted">{content.hero.demoLabel}</p>
                <span className="flex items-center gap-1.5 font-mono text-[10px] text-ink-muted">
                  <span className="h-1.5 w-1.5 rounded-full bg-success" aria-hidden="true" />
                  LIVE
                </span>
              </div>
              <div
                ref={slotRef}
                className="relative h-[360px] overflow-hidden rounded-card border border-line bg-surface"
              >
                {!WIDGET_KEY ? (
                  <div className="flex h-full flex-col gap-2.5 overflow-hidden p-4">
                    <DemoChatBubble role="customer" lang="bn">
                      আমার অর্ডার কোথায়? অর্ডার নম্বর ORD-2026-000101
                    </DemoChatBubble>
                    <DemoChatBubble role="bot" lang="bn">
                      আপনার অর্ডারটি ডেলিভারি সম্পন্ন হয়েছে। নিচে সর্বশেষ অবস্থা দেখুন।
                    </DemoChatBubble>
                    <div className="rounded-card border border-line bg-surface p-3 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-display font-semibold text-ink">অর্ডারের অবস্থা</span>
                        <span className="rounded-xs bg-success-soft px-2 py-0.5 font-mono text-[10px] font-medium text-success">
                          ডেলিভারি সম্পন্ন
                        </span>
                      </div>
                      <div className="nums mt-2 flex justify-between border-t border-line pt-2 text-ink-muted">
                        <span>অর্ডার নম্বর</span>
                        <strong className="text-ink">ORD-2026-000101</strong>
                      </div>
                    </div>
                  </div>
                ) : null}
              </div>
            </div>
          </StorefrontFrame>
        </div>
      </div>
    </section>
  );
}

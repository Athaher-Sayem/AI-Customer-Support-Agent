export type FaqItem = { question: string; answer: string };
export type Capability = { title: string; body: string };

export type Content = {
  metaTitle: string;
  metaDescription: string;
  brand: string;
  nav: { how: string; capabilities: string; pricing: string; faq: string; book: string; toggle: string };
  hero: {
    h1: string;
    sub: string;
    primaryCta: string;
    secondaryCta: string;
    storeUrl: string;
    storeName: string;
    demoLabel: string;
  };
  how: { title: string; sub: string; steps: Array<{ title: string; body: string }> };
  capabilities: {
    title: string;
    sub: string;
    provenanceTitle: string;
    provenanceBody: string;
    callouts: string[];
    orderTitle: string;
    orderBody: string;
    handoffTitle: string;
    handoffBody: string;
    gapsTitle: string;
    gapsBody: string;
    answerIt: string;
    gaps: Array<{ question: string; count: string }>;
  };
  trust: { title: string; points: Array<{ title: string; body: string }> };
  pricing: { title: string; sub: string; monthly: string; yearly: string; yearlyNote: string; perMonth: string; cta: string };
  faq: { title: string; sub: string };
  demo: {
    title: string;
    sub: string;
    name: string;
    business: string;
    phone: string;
    email: string;
    message: string;
    messagePlaceholder: string;
    submit: string;
    submitting: string;
    success: string;
    rateLimited: string;
    error: string;
    retry: string;
    errors: { name: string; business: string; phone: string; email: string };
  };
  footer: { rights: string; note: string };
};

export const en: Content = {
  metaTitle: "AI Customer Support Agent — Answer every customer in Bangla and English",
  metaDescription:
    "Connect your GitHub repo and read-only database. Your AI agent answers order and product questions in Bangla, English and Banglish, cites sources, and hands off to your team when needed.",
  brand: "AI Customer Support Agent",
  nav: {
    how: "How it works",
    capabilities: "Capabilities",
    pricing: "Pricing",
    faq: "FAQ",
    book: "Book a demo",
    toggle: "বাংলা",
  },
  hero: {
    h1: "Answer every customer in Bangla and English, day and night.",
    sub: "Connect your store schema and documents once. The bot verifies orders, tracks deliveries, cites your policies and hands off to a human when it should.",
    primaryCta: "Book a demo",
    secondaryCta: "See pricing",
    storeUrl: "demo-store.local",
    storeName: "Demo Store",
    demoLabel: "Live demo widget",
  },
  how: {
    title: "How it works",
    sub: "Three steps from your existing repo to a working support agent.",
    steps: [
      {
        title: "Connect your repo or upload your documents",
        body: "Point us at a GitHub repository and, optionally, a read-only database user. We clone with no code execution and inspect schema only.",
      },
      {
        title: "Confirm what the bot can see",
        body: "Review the proposed table mapping and status values, check the stack, then confirm. Nothing is used until you approve it.",
      },
      {
        title: "Paste one line of code",
        body: "Add the widget script to your storefront. The bot answers in Bangla, English and Banglish and escalates to your inbox.",
      },
    ],
  },
  capabilities: {
    title: "Built for real support conversations",
    sub: "Not just a chat box. Every answer is grounded and every handoff is tracked.",
    provenanceTitle: "Answers with provenance",
    provenanceBody:
      "When a customer asks about returns or delivery, the bot replies from your own policies and shows the document, page and passage behind the answer.",
    callouts: [
      "Bot replies stay on brand and cite the document title.",
      "Open any answer to inspect the exact passage and confidence.",
      "Wrong answers become a knowledge gap you can publish as an FAQ.",
    ],
    orderTitle: "Order tracking with verification",
    orderBody:
      "Customers confirm their order number plus the last 4 digits of the phone or email on the order. Only then do they see the 5-step delivery track, courier and tracking number.",
    handoffTitle: "Human handoff when it matters",
    handoffBody:
      "Refund complaints, repeated failures, lockouts and explicit requests for a person create a ticket, email your team and keep the conversation open for an agent to reply.",
    gapsTitle: "Knowledge gaps that close themselves",
    gapsBody:
      "Unanswered questions cluster together. Turn a cluster into a bilingual FAQ in a few clicks and the bot answers it next time.",
    answerIt: "Answer it",
    gaps: [
      { question: "Do you deliver nationwide?", count: "12" },
      { question: "Can I pay with bKash?", count: "8" },
      { question: "Can drones deliver on Mars?", count: "4" },
    ],
  },
  trust: {
    title: "Your data stays yours",
    points: [
      {
        title: "Read-only database access",
        body: "We query inside a read-only transaction and warn you if a database user can write. We never modify your data.",
      },
      {
        title: "Encrypted credentials",
        body: "Repository tokens and database passwords are encrypted at rest and never returned by the API or written to logs.",
      },
      {
        title: "Only confirmed schema is visible",
        body: "Every query uses bound parameters against the tables and columns you confirmed. Prompt injection cannot reach your database.",
      },
    ],
  },
  pricing: {
    title: "Simple pricing in BDT",
    sub: "Start small, upgrade when your support volume grows. All plans include Bangla and English.",
    monthly: "Monthly",
    yearly: "Yearly",
    yearlyNote: "2 months free on yearly billing",
    perMonth: "/month",
    cta: "Book a demo",
  },
  faq: { title: "Frequently asked questions", sub: "Everything you need to know before connecting your store." },
  demo: {
    title: "Book a demo",
    sub: "Tell us about your store and we will walk you through the widget with your own catalogue.",
    name: "Your name",
    business: "Business name",
    phone: "Phone number",
    email: "Email address",
    message: "What would you like to automate? (optional)",
    messagePlaceholder: "We answer 80 order questions a day…",
    submit: "Book a demo",
    submitting: "Sending…",
    success: "Thanks! We received your request and will contact you shortly.",
    rateLimited: "Too many requests. Please wait a moment and try again.",
    error: "We couldn't send your request. Check your connection and retry.",
    retry: "Retry",
    errors: {
      name: "Enter your name.",
      business: "Enter your business name.",
      phone: "Enter a valid Bangladeshi mobile number, like 01712345678.",
      email: "Enter a valid email address.",
    },
  },
  footer: { rights: "All rights reserved.", note: "Built with Django, React and pgvector." },
};

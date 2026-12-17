// PLACEHOLDER pricing — replace with real numbers before launch
export type PricingPlan = {
  id: string;
  nameEn: string;
  nameBn: string;
  monthlyBdt: number;
  yearlyBdt: number;
  featuresEn: string[];
  featuresBn: string[];
  featured?: boolean;
};

export const PRICING_PLANS: PricingPlan[] = [
  {
    id: "starter",
    nameEn: "Starter",
    nameBn: "স্টার্টার",
    monthlyBdt: 1490,
    yearlyBdt: 14900,
    featuresEn: ["1 storefront widget", "500 conversations / month", "Document knowledge base", "Email handoff"],
    featuresBn: ["১টি স্টোরফ্রন্ট উইজেট", "মাসে ৫০০ কথোপকথন", "ডকুমেন্ট নলেজ বেস", "ইমেইলে হস্তান্তর"],
  },
  {
    id: "growth",
    nameEn: "Growth",
    nameBn: "গ্রোথ",
    monthlyBdt: 3490,
    yearlyBdt: 34900,
    featured: true,
    featuresEn: [
      "Order tools + read-only database",
      "3,000 conversations / month",
      "Knowledge gap clustering & FAQ publishing",
      "Starter dashboard with team inbox",
    ],
    featuresBn: [
      "অর্ডার টুল ও রিড-অনলি ডেটাবেস",
      "মাসে ৩,০০০ কথোপকথন",
      "নলেজ গ্যাপ ক্লাস্টার ও FAQ প্রকাশ",
      "টিম ইনবক্সসহ ড্যাশবোর্ড",
    ],
  },
  {
    id: "business",
    nameEn: "Business",
    nameBn: "বিজনেস",
    monthlyBdt: 7990,
    yearlyBdt: 79900,
    featuresEn: [
      "Unlimited widgets & domains",
      "15,000 conversations / month",
      "Multiple agents & escalations",
      "Priority support and onboarding",
    ],
    featuresBn: [
      "আনলিমিটেড উইজেট ও ডোমেইন",
      "মাসে ১৫,০০০ কথোপকথন",
      "একাধিক এজেন্ট ও এসকেলেশন",
      "প্রায়োরিটি সাপোর্ট ও অনবোর্ডিং",
    ],
  },
];

export function formatBdt(value: number): string {
  return `৳${new Intl.NumberFormat("en-US").format(value)}`;
}

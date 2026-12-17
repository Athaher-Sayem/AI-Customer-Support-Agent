export type DemoProduct = { nameEn: string; nameBn: string; price: string; tint: string };

// Pure CSS product tiles (no external images) for the storefront demo.
export const DEMO_PRODUCTS: DemoProduct[] = [
  { nameEn: "Aarong Panjabi", nameBn: "আড়ং পাঞ্জাবি", price: "৳1,250", tint: "bg-primary-soft" },
  { nameEn: "Jamdani Saree", nameBn: "জামদানি শাড়ি", price: "৳3,200", tint: "bg-canvas" },
  { nameEn: "Sundarban Honey", nameBn: "সুন্দরবনের মধু", price: "৳850", tint: "bg-canvas" },
  { nameEn: "Rajshahi Silk", nameBn: "রাজশাহী সিল্ক", price: "৳2,400", tint: "bg-primary-soft" },
];

export const DEMO_HANDOFF = [
  { role: "customer", text: "আমার টাকা দুইবার কাটা হয়েছে, রিফান্ড চাই" },
  { role: "bot", text: "দুঃখিত, এটি আমি মানুষের কাছে পাঠাচ্ছি।" },
  { role: "agent", text: "হ্যালো, আমি নাবিলা। আপনার পেমেন্ট এখনই দেখছি।" },
];

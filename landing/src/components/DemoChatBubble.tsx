export default function DemoChatBubble({
  role,
  children,
  lang,
}: {
  role: "customer" | "bot" | "agent";
  children: React.ReactNode;
  lang?: string;
}) {
  const isCustomer = role === "customer";
  return (
    <div className={`flex ${isCustomer ? "justify-end" : "justify-start"}`}>
      <div
        lang={lang}
        className={`max-w-[85%] rounded-overlay px-3 py-2 text-sm leading-relaxed ${
          isCustomer
            ? "bg-primary text-primary-ink"
            : "border border-line bg-surface text-ink"
        }`}
      >
        {children}
      </div>
    </div>
  );
}

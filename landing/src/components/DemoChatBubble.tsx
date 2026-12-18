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
        className={`max-w-[88%] rounded-[14px] px-3.5 py-2.5 text-sm leading-relaxed ${
          isCustomer
            ? "rounded-br-[4px] bg-ink text-canvas"
            : "rounded-tl-[4px] border border-line bg-surface text-ink"
        }`}
      >
        {children}
      </div>
    </div>
  );
}

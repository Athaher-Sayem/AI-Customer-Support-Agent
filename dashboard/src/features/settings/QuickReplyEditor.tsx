import { useTranslation } from "react-i18next";
import { Plus, X } from "lucide-react";
import { Button, Input } from "@asc/design";

export default function QuickReplyEditor({
  language,
  items,
  disabled,
  onChange,
}: {
  language: "en" | "bn";
  items: string[];
  disabled?: boolean;
  onChange: (items: string[]) => void;
}) {
  const { t } = useTranslation();
  return (
    <div className="min-w-0 space-y-2.5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <p className="font-display text-sm font-semibold text-ink">
          {t("quickRepliesTitle")} · {language === "bn" ? t("langBn") : t("langEn")}
        </p>
        <span className="font-mono text-[10px] text-ink-muted">{t("quickRepliesHint")}</span>
      </div>
      {items.length === 0 ? (
        <p className="rounded-control border border-dashed border-line px-3 py-2.5 text-xs text-ink-muted">
          {t("quickRepliesHint")}
        </p>
      ) : (
        <ul className="space-y-2">
          {items.map((item, index) => (
            <li key={index} className="flex items-center gap-1.5">
              <label className="sr-only" htmlFor={`quick-${language}-${index}`}>
                {`${t("quickRepliesTitle")} ${language} ${index + 1}`}
              </label>
              <span
                aria-hidden="true"
                className="nums w-6 shrink-0 font-mono text-[10px] text-ink-muted"
              >
                {String(index + 1).padStart(2, "0")}
              </span>
              <Input
                id={`quick-${language}-${index}`}
                value={item}
                disabled={disabled}
                maxLength={120}
                lang={language}
                onChange={(event) => {
                  const next = [...items];
                  next[index] = event.target.value;
                  onChange(next);
                }}
              />
              <Button
                variant="ghost"
                size="icon"
                aria-label={t("removeReply")}
                disabled={disabled}
                onClick={() => onChange(items.filter((_, i) => i !== index))}
              >
                <X aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
              </Button>
            </li>
          ))}
        </ul>
      )}
      <Button
        variant="outline"
        size="sm"
        disabled={disabled || items.length >= 6}
        onClick={() => onChange([...items, ""])}
      >
        <Plus aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
        {t("addReply")}
      </Button>
    </div>
  );
}

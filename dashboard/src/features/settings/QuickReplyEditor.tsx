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
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium text-ink">
          {t("quickRepliesTitle")} · {language === "bn" ? t("langBn") : t("langEn")}
        </p>
        <span className="text-xs text-ink-muted">{t("quickRepliesHint")}</span>
      </div>
      <ul className="space-y-2">
        {items.map((item, index) => (
          <li key={index} className="flex items-center gap-2">
            <label className="sr-only" htmlFor={`quick-${language}-${index}`}>
              {`${t("quickRepliesTitle")} ${language} ${index + 1}`}
            </label>
            <Input
              id={`quick-${language}-${index}`}
              value={item}
              disabled={disabled}
              maxLength={120}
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

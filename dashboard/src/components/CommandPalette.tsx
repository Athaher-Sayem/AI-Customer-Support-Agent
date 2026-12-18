import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Search } from "lucide-react";
import { Input, Modal } from "@asc/design";

type Command = { labelKey: string; path: string };

export const COMMANDS: Command[] = [
  { labelKey: "openInbox", path: "/inbox" },
  { labelKey: "conversations", path: "/conversations" },
  { labelKey: "knowledge", path: "/knowledge" },
  { labelKey: "askTestQuestion", path: "/knowledge?tab=test" },
  { labelKey: "knowledgeGaps", path: "/knowledge-gaps" },
  { labelKey: "analytics", path: "/analytics" },
  { labelKey: "connections", path: "/connections" },
  { labelKey: "settings", path: "/settings" },
];

export default function CommandPalette({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setQuery("");
      const timer = window.setTimeout(() => inputRef.current?.focus(), 0);
      return () => window.clearTimeout(timer);
    }
    return undefined;
  }, [open]);

  const filtered = useMemo(() => {
    const value = query.trim().toLowerCase();
    if (!value) return COMMANDS;
    return COMMANDS.filter((command) => {
      const label = t(command.labelKey).toLowerCase();
      return label.includes(value) || command.path.toLowerCase().includes(value);
    });
  }, [query, t]);

  const choose = (command: Command) => {
    navigate(command.path);
    onClose();
  };

  return (
    <Modal open={open} onClose={onClose} title={t("commandPalette")} className="max-w-xl">
      <div className="relative">
        <Search
          aria-hidden="true"
          className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
        />
        <Input
          ref={inputRef}
          aria-label={t("searchCommands")}
          placeholder={t("searchCommands")}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && filtered[0]) {
              event.preventDefault();
              choose(filtered[0]);
            }
          }}
          className="pl-9"
        />
      </div>
      <ul className="mt-3 max-h-80 overflow-y-auto" role="listbox" aria-label={t("commandPalette")}>
        {filtered.map((command) => (
          <li key={command.path}>
            <button
              type="button"
              role="option"
              aria-selected="false"
              onClick={() => choose(command)}
              className="flex min-h-11 w-full items-center justify-between rounded-control px-3 py-2 text-left text-sm text-ink transition-colors duration-fast hover:bg-sunken"
            >
              <span className="font-medium">{t(command.labelKey)}</span>
              <span className="font-mono text-[11px] text-ink-muted">{command.path}</span>
            </button>
          </li>
        ))}
        {filtered.length === 0 ? (
          <li className="px-3 py-6 text-center text-sm text-ink-muted">—</li>
        ) : null}
      </ul>
    </Modal>
  );
}

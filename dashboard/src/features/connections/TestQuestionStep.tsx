import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Bot, Send, User } from "lucide-react";
import { Badge, Button, Card, Input } from "@asc/design";
import { askConnectionTestQuestion } from "@/api/connections";

export default function TestQuestionStep({ onDone }: { onDone: () => void }) {
  const { t } = useTranslation();
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [reply, setReply] = useState<string | null>(null);
  const [needsHuman, setNeedsHuman] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const ask = async (text: string) => {
    const cleaned = text.trim();
    if (!cleaned || asking) return;
    setAsking(true);
    setError(null);
    setReply(null);
    setNeedsHuman(false);
    try {
      const result = await askConnectionTestQuestion(cleaned);
      setReply(result.reply);
      setNeedsHuman(Boolean(result.needs_human));
    } catch (err) {
      setError(err instanceof Error ? err.message : t("loadFailed"));
    } finally {
      setAsking(false);
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void ask(question);
  };

  const suggestions = [t("suggestedWhereOrder"), "আমার অর্ডার কোথায়?", t("suggestedReturn")];

  return (
    <div className="space-y-5">
      <div className="border-b border-line pb-4">
        <p className="font-mono text-[10px] text-ink-muted">04 / TEST</p>
        <h2 className="mt-1.5 font-display text-2xl font-bold tracking-tight text-ink">{t("testTitle")}</h2>
        <p className="mt-1 text-sm text-ink-muted">{t("testSubtitle")}</p>
      </div>
      <div className="flex flex-wrap gap-2">
        {suggestions.map((suggestion) => (
          <button
            key={suggestion}
            type="button"
            disabled={asking}
            lang={/[\u0980-\u09FF]/.test(suggestion) ? "bn" : "en"}
            onClick={() => {
              setQuestion(suggestion);
              void ask(suggestion);
            }}
            className="min-h-10 rounded-control border border-line bg-surface px-3.5 py-2 text-sm text-ink transition-colors duration-fast hover:border-line-strong hover:bg-sunken disabled:opacity-50"
          >
            {suggestion}
          </button>
        ))}
      </div>
      <form onSubmit={submit} className="space-y-2">
        <label htmlFor="test-question-input" className="block text-sm font-medium text-ink">
          {t("testQuestionLabel")}
        </label>
        <div className="flex flex-wrap gap-2">
          <Input
            id="test-question-input"
            className="min-w-[200px] flex-1"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder={t("testQuestionLabel")}
          />
          <Button type="submit" loading={asking} disabled={!question.trim()}>
            <Send aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
            {asking ? t("testAsking") : t("testAsk")}
          </Button>
        </div>
      </form>
      {error ? (
        <p role="alert" className="rounded-control border-l-2 border-danger bg-danger-soft px-3.5 py-2.5 text-sm text-ink">
          {error}
        </p>
      ) : null}
      {reply !== null ? (
        <Card aria-live="polite" className="space-y-4 bg-canvas p-5">
          <div className="flex items-start gap-2.5">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-control border border-line bg-surface text-ink">
              <User aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
            </span>
            <p className="text-sm leading-relaxed text-ink">{question}</p>
          </div>
          <div className="flex items-start gap-2.5">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-control bg-primary text-primary-ink">
              <Bot aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
            </span>
            <div className="space-y-1.5">
              <p className="text-sm leading-relaxed text-ink">{reply}</p>
              {needsHuman ? <Badge variant="warning">{t("needsHuman")}</Badge> : null}
            </div>
          </div>
          {needsHuman ? (
            <p role="alert" className="border-t border-line pt-3 text-sm text-ink-muted">
              {t("testNeedHuman")}
            </p>
          ) : null}
        </Card>
      ) : null}
      <div className="flex justify-end">
        <Button onClick={onDone}>{t("testDone")}</Button>
      </div>
    </div>
  );
}

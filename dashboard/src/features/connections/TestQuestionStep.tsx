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
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-semibold text-ink">{t("testTitle")}</h2>
        <p className="mt-1 text-sm text-ink-muted">{t("testSubtitle")}</p>
      </div>
      <div className="flex flex-wrap gap-2">
        {suggestions.map((suggestion) => (
          <Button
            key={suggestion}
            variant="outline"
            size="sm"
            disabled={asking}
            onClick={() => {
              setQuestion(suggestion);
              void ask(suggestion);
            }}
          >
            {suggestion}
          </Button>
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
        <p role="alert" className="rounded-card border border-danger bg-surface px-4 py-3 text-sm text-ink">
          {error}
        </p>
      ) : null}
      {reply !== null ? (
        <Card aria-live="polite" className="space-y-2">
          <div className="flex items-start gap-2">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary-soft text-primary">
              <User aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
            </span>
            <p className="text-sm text-ink">{question}</p>
          </div>
          <div className="flex items-start gap-2">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary text-primary-ink">
              <Bot aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
            </span>
            <div className="space-y-1">
              <p className="text-sm text-ink">{reply}</p>
              {needsHuman ? <Badge variant="warning">{t("needsHuman")}</Badge> : null}
            </div>
          </div>
          {needsHuman ? (
            <p role="alert" className="text-sm text-ink-muted">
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

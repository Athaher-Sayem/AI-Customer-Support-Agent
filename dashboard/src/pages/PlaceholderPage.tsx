import { useTranslation } from "react-i18next";
import { Card } from "@asc/design";

export default function PlaceholderPage({
  titleKey,
  bodyKey,
}: {
  titleKey: string;
  bodyKey: string;
}) {
  const { t } = useTranslation();
  return (
    <section className="mx-auto max-w-3xl">
      <h1 className="mb-4 text-2xl font-semibold text-ink">{t(titleKey)}</h1>
      <Card>
        <p className="text-md text-ink-muted">{t(bodyKey)}</p>
      </Card>
    </section>
  );
}

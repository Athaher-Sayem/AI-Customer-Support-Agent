import { useTranslation } from "react-i18next";
import { AlertCircle } from "lucide-react";
import { Button, Card, Skeleton } from "@asc/design";
import type { SchemaTable } from "@/api/connections";
import { conceptLabelKey } from "@/api/connections";
import MappingRow, { type EditableMappingRow } from "./MappingRow";

export default function MappingTable({
  rows,
  tables,
  errors,
  saving,
  confirming,
  disabled,
  onChange,
  onSave,
  onConfirm,
}: {
  rows: EditableMappingRow[];
  tables: SchemaTable[];
  errors: string[];
  saving: boolean;
  confirming: boolean;
  disabled?: boolean;
  onChange: (concept: string, patch: Partial<EditableMappingRow>) => void;
  onSave: () => void;
  onConfirm: () => void;
}) {
  const { t } = useTranslation();
  const missingRequired = rows
    .filter((row) => !row.table_name || !row.column_name)
    .map((row) => row.concept);
  const locked = Boolean(disabled);

  if (tables.length === 0) {
    return (
      <Card>
        <Skeleton className="h-5 w-48" />
        <p className="mt-3 text-sm text-ink-muted">{t("loadFailed")}</p>
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-semibold text-ink">{t("mappingTitle")}</h2>
        <p className="mt-1 text-sm text-ink-muted">{t("mappingSubtitle")}</p>
      </div>

      {errors.length > 0 ? (
        <div
          role="alert"
          className="rounded-card border border-danger bg-surface px-4 py-3 text-sm text-ink"
        >
          <p className="flex items-center gap-2 font-semibold text-danger">
            <AlertCircle aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
            {t("mappingFixErrors")}
          </p>
          <ul className="mt-1 list-disc pl-6 text-ink">
            {errors.map((error, index) => (
              <li key={`${error}-${index}`}>{error}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {missingRequired.length > 0 && errors.length === 0 ? (
        <p role="status" className="text-sm text-ink-muted">
          {t("mappingFixErrors")}{" "}
          {missingRequired.map((concept) => `${t(conceptLabelKey(concept))} (${concept})`).join(", ")}
        </p>
      ) : null}

      <div className="overflow-x-auto rounded-card border border-line bg-surface">
        <table className="w-full min-w-[640px] border-collapse text-left">
          <caption className="sr-only">{t("mappingTitle")}</caption>
          <thead>
            <tr className="border-b border-line bg-canvas text-xs uppercase tracking-wide text-ink-muted">
              <th scope="col" className="px-3 py-2">
                {t("concept")}
              </th>
              <th scope="col" className="px-3 py-2">
                {t("table")}
              </th>
              <th scope="col" className="px-3 py-2">
                {t("column")}
              </th>
              <th scope="col" className="px-3 py-2">
                {t("confidence")}
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <MappingRow
                key={row.concept}
                row={row}
                tables={tables}
                disabled={locked || saving || confirming}
                onChange={(patch) => onChange(row.concept, patch)}
              />
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <Button variant="outline" onClick={onSave} loading={saving} disabled={locked || confirming}>
          {saving ? t("savingMapping") : t("saveMapping")}
        </Button>
        <Button onClick={onConfirm} loading={confirming} disabled={locked || saving}>
          {confirming ? t("confirmingMapping") : t("confirmMapping")}
        </Button>
      </div>
    </div>
  );
}

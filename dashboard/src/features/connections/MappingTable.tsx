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
    <div className="space-y-5">
      <div>
        <p className="font-mono text-[10px] text-ink-muted">03 / MAPPING</p>
        <h2 className="mt-1 font-display text-2xl font-bold tracking-tight text-ink">{t("mappingTitle")}</h2>
        <p className="mt-1 max-w-2xl text-sm text-ink-muted">{t("mappingSubtitle")}</p>
      </div>

      {errors.length > 0 ? (
        <div role="alert" className="rounded-control border-l-2 border-danger bg-danger-soft px-4 py-3 text-sm text-ink">
          <p className="flex items-center gap-2 font-semibold text-danger">
            <AlertCircle aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
            {t("mappingFixErrors")}
          </p>
          <ul className="mt-1.5 list-disc space-y-0.5 pl-5">
            {errors.map((error, index) => (
              <li key={`${error}-${index}`}>{error}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {missingRequired.length > 0 && errors.length === 0 ? (
        <p role="status" className="rounded-control border border-dashed border-line-strong px-3.5 py-2.5 text-sm text-ink-muted">
          {t("mappingFixErrors")}{" "}
          {missingRequired.map((concept) => `${t(conceptLabelKey(concept))} (${concept})`).join(", ")}
        </p>
      ) : null}

      <div className="overflow-x-auto rounded-card border border-line bg-surface">
        <table className="w-full min-w-[680px] border-collapse text-left">
          <caption className="sr-only">{t("mappingTitle")}</caption>
          <thead>
            <tr className="border-b border-line bg-canvas font-mono text-[10px] tracking-[0.06em] text-ink-muted">
              <th scope="col" className="px-4 py-2.5 font-medium">
                {t("concept")}
              </th>
              <th scope="col" className="px-4 py-2.5 font-medium">
                {t("table")}
              </th>
              <th scope="col" className="px-4 py-2.5 font-medium">
                {t("column")}
              </th>
              <th scope="col" className="px-4 py-2.5 font-medium">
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

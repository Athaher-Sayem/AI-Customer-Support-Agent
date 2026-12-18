import { useTranslation } from "react-i18next";
import { Badge, Input, Select } from "@asc/design";
import type { SchemaTable } from "@/api/connections";
import { conceptLabelKey } from "@/api/connections";

export type EditableMappingRow = {
  concept: string;
  table_name: string;
  column_name: string;
  config: Record<string, unknown>;
  confidence: number;
  needs_review: boolean;
  confirmed?: boolean;
};

const DEFAULT_VALUE_MAP_STATUSES = ["delivered", "shipped", "cancelled", "pending"];

function valueMapOf(config: Record<string, unknown>): Record<string, string[]> {
  const raw = config.value_map;
  if (!raw || typeof raw !== "object") return {};
  const out: Record<string, string[]> = {};
  for (const [canonical, values] of Object.entries(raw as Record<string, unknown>)) {
    if (Array.isArray(values)) out[canonical] = values.map((v) => String(v));
    else if (typeof values === "string") out[canonical] = [values];
  }
  return out;
}

export function confidenceTier(confidence: number): "high" | "medium" | "low" {
  if (confidence >= 0.8) return "high";
  if (confidence >= 0.5) return "medium";
  return "low";
}

export default function MappingRow({
  row,
  tables,
  disabled,
  onChange,
}: {
  row: EditableMappingRow;
  tables: SchemaTable[];
  disabled: boolean;
  onChange: (patch: Partial<EditableMappingRow>) => void;
}) {
  const { t } = useTranslation();
  const label = t(conceptLabelKey(row.concept));
  const table = tables.find((candidate) => candidate.name === row.table_name);
  const columns = table?.columns ?? [];
  const tier = confidenceTier(row.confidence);
  const tierLabel = t(
    tier === "high" ? "confidenceHigh" : tier === "medium" ? "confidenceMedium" : "confidenceLow",
  );
  const tierVariant = tier === "high" ? "success" : tier === "medium" ? "info" : "outline";
  const valueMap = valueMapOf(row.config);
  const statuses = Array.from(new Set([...DEFAULT_VALUE_MAP_STATUSES, ...Object.keys(valueMap)]));

  const changeTable = (tableName: string) => {
    const nextTable = tables.find((candidate) => candidate.name === tableName);
    const keepColumn = nextTable?.columns.some((c) => c.name === row.column_name);
    onChange({
      table_name: tableName,
      column_name: keepColumn ? row.column_name : (nextTable?.columns[0]?.name ?? ""),
    });
  };

  const changeValueMap = (canonical: string, rawText: string) => {
    const nextValueMap = { ...valueMap };
    const values = rawText
      .split(",")
      .map((value) => value.trim())
      .filter(Boolean);
    if (values.length) nextValueMap[canonical] = values;
    else delete nextValueMap[canonical];
    onChange({ config: { ...row.config, value_map: nextValueMap } });
  };

  return (
    <>
      <tr className="border-b border-line align-top last:border-b-0">
        <th scope="row" className="px-4 py-3.5 text-left">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-display text-sm font-semibold text-ink">{label}</span>
            {row.needs_review ? <Badge variant="warning">{t("needsReview")}</Badge> : null}
          </div>
          <code className="mt-1 block font-mono text-[10px] text-ink-muted">{row.concept}</code>
        </th>
        <td className="px-4 py-3.5">
          <label className="sr-only" htmlFor={`table-${row.concept}`}>
            {`${t("table")}: ${label}`}
          </label>
          <Select
            id={`table-${row.concept}`}
            aria-label={`${t("table")}: ${label}`}
            value={row.table_name}
            disabled={disabled}
            className="min-h-10 py-1.5 text-sm"
            onChange={(event) => changeTable(event.target.value)}
          >
            <option value="">{t("chooseTable")}</option>
            {tables.map((candidate) => (
              <option key={candidate.name} value={candidate.name}>
                {candidate.name}
              </option>
            ))}
          </Select>
        </td>
        <td className="px-4 py-3.5">
          <label className="sr-only" htmlFor={`column-${row.concept}`}>
            {`${t("column")}: ${label}`}
          </label>
          <Select
            id={`column-${row.concept}`}
            aria-label={`${t("column")}: ${label}`}
            value={row.column_name}
            disabled={disabled || columns.length === 0}
            className="min-h-10 py-1.5 font-mono text-xs"
            onChange={(event) => onChange({ column_name: event.target.value })}
          >
            <option value="">{t("chooseColumn")}</option>
            {columns.map((column) => (
              <option key={column.name} value={column.name}>
                {column.name} · {column.type}
              </option>
            ))}
          </Select>
        </td>
        <td className="px-4 py-3.5">
          <Badge variant={tierVariant}>{`${tierLabel} · ${Math.round(row.confidence * 100)}%`}</Badge>
        </td>
      </tr>
      {row.concept === "order_status" ? (
        <tr className="border-b border-line bg-canvas last:border-b-0">
          <td colSpan={4} className="px-4 py-4">
            <p className="mb-3 font-mono text-[10px] text-ink-muted">VALUE MAP · RAW → CANONICAL</p>
            <div className="grid gap-3 sm:grid-cols-2">
              {statuses.map((canonical) => {
                const values = valueMap[canonical] ?? [];
                return (
                  <div key={canonical}>
                    <label
                      htmlFor={`value-map-${canonical}`}
                      className="mb-1 block text-xs font-medium text-ink"
                    >
                      {t("valueMapLabel", { status: canonical })}
                    </label>
                    <Input
                      id={`value-map-${canonical}`}
                      aria-label={t("valueMapLabel", { status: canonical })}
                      placeholder={t("valueMapHint")}
                      className="min-h-10 bg-surface py-1.5 text-sm"
                      value={values.join(", ")}
                      disabled={disabled}
                      onChange={(event) => changeValueMap(canonical, event.target.value)}
                    />
                    {values.length ? (
                      <div className="mt-1.5 flex flex-wrap gap-1">
                        {values.map((raw) => (
                          <Badge key={`${canonical}-${raw}`} variant="outline">
                            {`${raw} → ${canonical}`}
                          </Badge>
                        ))}
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
          </td>
        </tr>
      ) : null}
    </>
  );
}

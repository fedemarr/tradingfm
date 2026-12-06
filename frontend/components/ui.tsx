"use client";
import { useState } from "react";
import type { Row } from "../lib/types";
import { date } from "../lib/api";

export type Field = {
  name: string;
  label: string;
  type?: string;
  options?: { value: string; label: string }[];
  value?: string | number | boolean;
  required?: boolean;
  hint?: string;
};
export const options = (items: string[]) =>
  items.map((value) => ({ value, label: value }));
const labels: Record<string, string> = {
  income: "Ingreso",
  expense: "Gasto",
  contribution: "Aporte",
  withdrawal: "Retiro",
  buy: "Compra",
  sell: "Venta",
  transfer: "Transferencia propia",
  dividend: "Dividendo",
  interest: "Interés",
  amortization: "Amortización",
  subscription: "Suscripción",
  redemption: "Rescate",
  fee: "Comisión",
  tax: "Impuesto",
  split: "Ajuste de cantidad",
  stock: "Acción",
  cedear: "CEDEAR",
  etf: "ETF",
  bond: "Bono",
  on: "Obligación negociable",
  fund: "Fondo común",
  simulation: "Simulación",
  manual: "Manual",
  unit: "Por unidad",
  per_100_nominal: "Por 100 nominales",
  manual_only: "Valuación manual",
  settled: "Conciliado",
  reserved: "Reservado",
  uncertain: "Incierto / bloqueado",
  planning: "Planificación",
  trading: "Trading",
};
function cell(key: string, value: unknown) {
  if (["at", "created_at", "as_of", "valid_until"].includes(key))
    return date(value);
  if (value === null || value === undefined) return "—";
  if (typeof value === "object") return JSON.stringify(value);
  if (typeof value === "boolean") return value ? "Sí" : "No";
  const text = String(value);
  return ["type", "side", "mode", "quote_basis", "module", "status"].includes(
    key,
  )
    ? labels[text] || text
    : text;
}
export function Form({
  title,
  fields,
  onSubmit,
  submit = "Guardar registro",
  children,
}: {
  title: string;
  fields: Field[];
  onSubmit: (body: Row) => Promise<void>;
  submit?: string;
  children?: React.ReactNode;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  return (
    <form
      className="form-card"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setError("");
        setDone(false);
        const data = new FormData(e.currentTarget);
        const body: Row = {};
        for (const f of fields) {
          const value = data.get(f.name);
          body[f.name] =
            f.type === "checkbox"
              ? value === "on"
              : f.type === "datetime-local"
                ? new Date(String(value)).toISOString()
                : f.type === "integer"
                  ? Number(value)
                  : String(value ?? "");
        }
        try {
          await onSubmit(body);
          setDone(true);
        } catch (e) {
          setError(e instanceof Error ? e.message : "Error al guardar");
        } finally {
          setBusy(false);
        }
      }}
    >
      <h3>{title}</h3>
      {children}
      <div className="fields">
        {fields.map((f) => (
          <label key={f.name}>
            {f.label}
            {f.type === "checkbox" ? (
              <input
                name={f.name}
                type="checkbox"
                defaultChecked={Boolean(f.value)}
              />
            ) : f.options ? (
              <select
                name={f.name}
                defaultValue={String(f.value ?? f.options[0]?.value ?? "")}
                required={f.required !== false}
              >
                {f.options.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            ) : f.type === "textarea" ? (
              <textarea
                name={f.name}
                defaultValue={String(f.value ?? "")}
                required={f.required !== false}
                maxLength={500}
              />
            ) : (
              <input
                name={f.name}
                type={f.type === "integer" ? "number" : f.type || "text"}
                step={f.type === "number" ? "any" : undefined}
                defaultValue={String(f.value ?? "")}
                required={f.required !== false}
                maxLength={f.type === "text" || !f.type ? 160 : undefined}
              />
            )}
            {f.hint && <small>{f.hint}</small>}
          </label>
        ))}
      </div>
      <button className="primary" disabled={busy}>
        {busy ? "Guardando…" : submit}
      </button>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {done && (
        <p className="success" role="status">
          Registro guardado.
        </p>
      )}
    </form>
  );
}
export function Panel({
  title,
  note,
  children,
  className = "",
}: {
  title: string;
  note?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel ${className}`}>
      <div className="panel-head">
        <h3>{title}</h3>
        {note && <span className="muted">{note}</span>}
      </div>
      {children}
    </section>
  );
}
export function Metric({
  label,
  value,
  note,
  accent,
}: {
  label: string;
  value: string;
  note?: string;
  accent?: boolean;
}) {
  return (
    <div className="metric">
      <span>{label}</span>
      <strong className={accent ? "accent" : ""}>{value}</strong>
      <small>{note}</small>
    </div>
  );
}
export function Empty({ children }: { children: React.ReactNode }) {
  return <div className="empty">{children}</div>;
}
export function Table({
  columns,
  rows,
}: {
  columns: { key: string; label: string }[];
  rows: Row[];
}) {
  return rows.length === 0 ? (
    <Empty>Todavía no hay registros.</Empty>
  ) : (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key}>{c.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={String(r.id ?? i)}>
              {columns.map((c) => (
                <td key={c.key}>{cell(c.key, r[c.key])}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function Chart({ values, label }: { values: number[]; label: string }) {
  if (!values.length) return <Empty>Sin serie disponible.</Empty>;
  const min = Math.min(...values),
    max = Math.max(...values);
  const path = values
    .map(
      (v, i) =>
        `${(i * 700) / Math.max(1, values.length - 1)},${130 - ((v - min) / (max - min || 1)) * 110}`,
    )
    .join(" ");
  return (
    <svg className="chart" viewBox="0 0 700 160" role="img" aria-label={label}>
      <defs>
        <linearGradient id="area" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="var(--accent)" stopOpacity=".2" />
          <stop offset="1" stopColor="var(--accent)" stopOpacity="0" />
        </linearGradient>
      </defs>
      {[30, 80, 130].map((y) => (
        <line
          key={y}
          x1="0"
          x2="700"
          y1={y}
          y2={y}
          stroke="var(--line)"
          strokeDasharray="4 6"
        />
      ))}
      <polygon points={`0,155 ${path} 700,155`} fill="url(#area)" />
      <polyline
        points={path}
        stroke="var(--accent)"
        strokeWidth="2.5"
        fill="none"
      />
    </svg>
  );
}

"use client";
import { Form, options, type Field } from "./ui";
import type { Row, State } from "../lib/types";

export const currencies = options(["ARS", "USD", "USDT"]);
const at: Field = {
  name: "at",
  label: "Fecha y hora de ejecución",
  type: "datetime-local",
  value: new Date(Date.now() - new Date().getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16),
};
const number = (
  name: string,
  label: string,
  value: string | number = "0",
): Field => ({ name, label, type: "number", value });
export const movementTypes = [
  { value: "income", label: "Ingreso" },
  { value: "expense", label: "Gasto" },
  { value: "contribution", label: "Aporte externo" },
  { value: "withdrawal", label: "Retiro" },
  { value: "buy", label: "Compra" },
  { value: "sell", label: "Venta" },
  { value: "transfer", label: "Transferencia propia" },
  { value: "dividend", label: "Dividendo" },
  { value: "interest", label: "Interés" },
  { value: "amortization", label: "Amortización (reduce nominales)" },
  { value: "subscription", label: "Suscripción FCI" },
  { value: "redemption", label: "Rescate FCI" },
  { value: "fee", label: "Comisión" },
  { value: "tax", label: "Retención / impuesto" },
  { value: "split", label: "Split / ajuste de cantidad" },
];
export function InvestmentForms({
  data,
  save,
}: {
  data: State;
  save: (path: string, body: Row) => Promise<void>;
}) {
  const instruments = [
    { value: "", label: "No corresponde" },
    ...data.instrument.map((i) => ({
      value: i.id,
      label: `${i.ticker} · ${i.market} · ${i.type} · ${i.currency}`,
    })),
  ];
  return (
    <div className="forms-grid">
      <Form
        title="Registrar movimiento"
        onSubmit={(b) => save("movements", b)}
        fields={[
          { name: "type", label: "Tipo de movimiento", options: movementTypes },
          { name: "account", label: "Cuenta / broker", value: "Banco" },
          {
            name: "destination",
            label: "Cuenta destino (transferencia)",
            required: false,
          },
          {
            name: "instrument",
            label: "Instrumento",
            options: instruments,
            required: false,
          },
          { name: "currency", label: "Moneda original", options: currencies },
          number("amount", "Importe (total en convención manual)"),
          number("quantity", "Cantidad / nominales / multiplicador split"),
          number("price", "Precio según convención"),
          number("fees", "Comisiones informadas"),
          number("taxes", "Impuestos informados"),
          at,
          { name: "note", label: "Nota", required: false },
        ]}
      >
        <p className="muted">
          Una transferencia propia no es ingreso. Para comprar usá el
          instrumento local correcto. Split: cantidad es el multiplicador y
          conserva el costo.
        </p>
      </Form>
      <Form
        title="Agregar instrumento"
        onSubmit={(b) => save("instruments", b)}
        fields={[
          { name: "name", label: "Nombre" },
          { name: "ticker", label: "Ticker" },
          { name: "market", label: "Mercado", value: "BYMA" },
          {
            name: "currency",
            label: "Moneda de liquidación",
            options: currencies,
          },
          {
            name: "type",
            label: "Clase",
            options: [
              { value: "stock", label: "Acción" },
              { value: "cedear", label: "CEDEAR (acción o ETF)" },
              { value: "etf", label: "ETF directo" },
              { value: "bond", label: "Bono" },
              { value: "on", label: "Obligación negociable" },
              { value: "fund", label: "Fondo común" },
            ],
          },
          {
            name: "quote_basis",
            label: "Convención de precio",
            options: [
              { value: "unit", label: "Por unidad" },
              { value: "per_100_nominal", label: "Por 100 nominales" },
              {
                value: "manual_only",
                label: "Solo importe / valuación manual",
              },
            ],
          },
          ...["underlying", "issuer", "sector", "country"].map((name, i) => ({
            name,
            label: ["Subyacente (CEDEAR)", "Emisor", "Sector", "País"][i],
            required: false,
          })),
        ]}
      />
      <Form
        title="Cotización manual"
        onSubmit={(b) => save("prices", b)}
        fields={[
          {
            name: "instrument",
            label: "Instrumento",
            options: instruments.filter((x) => x.value),
          },
          number("value", "Precio o valor total manual", "1"),
          { name: "currency", label: "Moneda", options: currencies },
          {
            name: "source",
            label: "Fuente",
            value: "Carga manual del usuario",
          },
          at,
          {
            name: "account",
            label: "Cuenta (obligatoria para valor total)",
            required: false,
          },
          {
            name: "manual_total",
            label: "Es una valuación total de la tenencia",
            type: "checkbox",
          },
        ]}
      />
      <Form
        title="Tipo de cambio explícito"
        onSubmit={(b) => save("fx", b)}
        fields={[
          { name: "base", label: "Moneda origen", options: currencies },
          {
            name: "quote",
            label: "Moneda destino",
            options: currencies,
            value: "USD",
          },
          number("rate", "Unidades destino por 1 origen", "0.001"),
          {
            name: "source",
            label: "Fuente",
            value: "Carga manual del usuario",
          },
          {
            name: "method",
            label: "Referencia / metodología",
            value: "MEP informado por el usuario",
          },
          at,
        ]}
      />
      <Form
        title="Ratio histórico de CEDEAR"
        onSubmit={(b) => save("ratios", b)}
        fields={[
          {
            name: "instrument",
            label: "CEDEAR",
            options: instruments.filter((x) =>
              data.instrument.some(
                (i) => i.id === x.value && i.type === "cedear",
              ),
            ),
          },
          number(
            "certificates_per_underlying",
            "Certificados por 1 subyacente",
            "20",
          ),
          {
            name: "source",
            label: "Fuente / resolución",
            value: "Carga manual a verificar",
          },
          at,
        ]}
      >
        <p className="muted">
          Registrar un ratio no ajusta cantidades históricas. Registrá también
          el split cuando corresponda.
        </p>
      </Form>
      <Form
        title="Nuevo objetivo"
        onSubmit={(b) => save("goals", b)}
        fields={[
          { name: "name", label: "Objetivo" },
          { name: "currency", label: "Moneda objetivo", options: currencies },
          number("target", "Meta", "10000"),
          number("monthly", "Aporte previsto", "100"),
          {
            name: "horizon_months",
            label: "Horizonte en meses",
            type: "integer",
            value: 24,
          },
          {
            name: "priority",
            label: "Prioridad",
            options: options(["alta", "media", "baja"]),
          },
        ]}
      />
    </div>
  );
}
export function TradeForm({
  save,
}: {
  save: (path: string, body: Row) => Promise<void>;
}) {
  return (
    <Form
      title="Informar una ejecución"
      onSubmit={(b) => save("trades", b)}
      submit="Registrar ejecución"
      fields={[
        {
          name: "mode",
          label: "Cartera de trading",
          options: [
            { value: "simulation", label: "Simulación · operación ficticia" },
            { value: "manual", label: "Manual · ejecución que ya realicé" },
          ],
        },
        {
          name: "symbol",
          label: "Activo",
          options: options(["BTCUSDT", "ETHUSDT"]),
        },
        {
          name: "side",
          label: "Lado",
          options: [
            { value: "buy", label: "Entrada / compra parcial" },
            { value: "sell", label: "Salida / venta parcial" },
          ],
        },
        number("quantity", "Cantidad", "0.001"),
        number("price", "Precio de ejecución", "60000"),
        number("fees", "Comisión real (manual)"),
        number("stop", "Stop de seguimiento", "57000"),
        number("target", "Objetivo", "66000"),
        at,
        { name: "note", label: "Nota de ejecución", required: false },
      ]}
    >
      <p className="muted">
        En simulación se aplican comisión y deslizamiento configurados. En
        manual se guarda tu ejecución, sin enviar órdenes.
      </p>
    </Form>
  );
}
export function ProfileForm({
  data,
  save,
}: {
  data: State;
  save: (path: string, body: Row) => Promise<void>;
}) {
  const labels: Record<string, string> = {
    country: "País",
    tax_residence: "Residencia fiscal",
    income_currency: "Monedas de ingresos",
    expense_currency: "Monedas de gastos",
    goal_currency: "Monedas de objetivos",
    debt_details: "Deudas, mínimos y costos conocidos (o sin deuda)",
    emergency_details: "Fondo de emergencia actual y necesario",
    liquidity_needs: "Necesidades de liquidez",
    horizon_priority: "Horizontes y prioridades",
    loss_tolerance: "Tolerancia a pérdidas",
    loss_capacity: "Capacidad económica de soportar pérdidas",
    current_portfolio: "Cartera actual",
    restrictions: "Restricciones personales (o ninguna)",
  };
  return (
    <Form
      title="Tu contexto financiero"
      onSubmit={(b) => save("profile", b)}
      fields={Object.entries(labels).map(([name, label]) => ({
        name,
        label,
        value: String(data.profile[name] || ""),
        type: "textarea",
      }))}
    >
      <p className="muted">
        No se infiere tu perfil. Al solicitar una revisión IA se envían estas
        preferencias financieras, el escenario y objetivos sin sus nombres. No
        incluyas documentos, claves ni números de cuenta. La descripción libre
        de tu cartera, brokers y notas de movimientos permanece local.
      </p>
    </Form>
  );
}
export const scenarioFields: Field[] = [
  { name: "currency", label: "Moneda del escenario", options: currencies },
  number("income", "Ingresos mensuales", "1800000"),
  number("expenses", "Gastos mensuales", "950000"),
  number("commitments", "Deudas y compromisos", "100000"),
  number("reserve", "Reserva que no vas a invertir", "250000"),
  number("contribution", "Aporte elegido", "200000"),
  { name: "months", label: "Meses", type: "integer", value: 24 },
  number("annual_return", "Rendimiento anual hipotético (−0.2 = −20%)", "-0.1"),
  number("alloc_cash", "Asignación elegida: liquidez (%)", "0"),
  number("alloc_fixed", "Asignación elegida: renta fija (%)", "0"),
  number("alloc_equity", "Asignación elegida: renta variable (%)", "0"),
  number("alloc_other", "Asignación elegida: otras categorías (%)", "0"),
];

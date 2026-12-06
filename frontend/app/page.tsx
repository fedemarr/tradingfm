"use client";
import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  ArrowDownToLine,
  ArrowUpRight,
  Bell,
  ChartNoAxesCombined,
  CircleDollarSign,
  FlaskConical,
  House,
  Layers3,
  Menu,
  Moon,
  Plug,
  RefreshCw,
  ShieldCheck,
  Sun,
  Wallet,
  X,
} from "lucide-react";
import { request, money, date } from "../lib/api";
import type { Row, State } from "../lib/types";
import {
  Chart,
  Empty,
  Form,
  Metric,
  Panel,
  Table,
  options,
} from "../components/ui";
import {
  InvestmentForms,
  ProfileForm,
  TradeForm,
  scenarioFields,
} from "../components/forms";

const pages = [
  { name: "Inicio", icon: House },
  { name: "Trading", icon: ChartNoAxesCombined },
  { name: "Mis inversiones", icon: Wallet },
  { name: "Plan mensual", icon: Layers3 },
  { name: "Riesgo", icon: ShieldCheck },
  { name: "Integraciones", icon: Plug },
  { name: "Presupuesto IA", icon: CircleDollarSign },
];
const columns = (names: [string, string][]) =>
  names.map(([key, label]) => ({ key, label }));
export default function Page() {
  const [page, setPage] = useState("Inicio");
  const [workspace, setWorkspace] = useState("demo");
  const [data, setData] = useState<State | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [theme, setTheme] = useState("dark");
  const [menu, setMenu] = useState(false);
  const [notifications, setNotifications] = useState(false);
  const [reference, setReference] = useState("USD");
  const [tradeMode, setTradeMode] = useState("simulation");
  const [tab, setTab] = useState("Cartera");
  const [scenario, setScenario] = useState<Row | null>(null);
  const [csv, setCsv] = useState("");
  const [preview, setPreview] = useState<Row | null>(null);
  const [message, setMessage] = useState("");
  const load = useCallback(async () => {
    setError("");
    try {
      setData(await request<State>(`state?reference=${reference}`, workspace));
    } catch (e) {
      setError(e instanceof Error ? e.message : "API no disponible");
    }
  }, [workspace, reference]);
  useEffect(() => {
    let ignore = false;
    request<State>(`state?reference=${reference}`, workspace)
      .then((d) => {
        if (!ignore) {
          setData(d);
          setError("");
        }
      })
      .catch((e) => {
        if (!ignore) setError(String(e));
      });
    return () => {
      ignore = true;
    };
  }, [workspace, reference]);
  useEffect(() => {
    const timer = setInterval(() => {
      void load();
    }, 30000);
    return () => clearInterval(timer);
  }, [load]);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);
  const save = async (path: string, body: Row) => {
    await request(path, workspace, body);
    await load();
  };
  const action = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setMessage("");
    setError("");
    try {
      await fn();
      await load();
      setMessage("Acción completada.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Error inesperado");
    } finally {
      setBusy(false);
    }
  };
  const ai = (module: string) =>
    action(async () => {
      const result = await request<Row>("ai", workspace, {
        module,
        mode: tradeMode,
      });
      setMessage(JSON.stringify(result));
    });
  const go = (name: string) => {
    setPage(name);
    setMenu(false);
    setMessage("");
  };
  const switchWorkspace = (value: string) => {
    setData(null);
    setWorkspace(value);
    setScenario(null);
    setPreview(null);
    setCsv("");
    setMessage("");
  };
  return (
    <div className="app-shell">
      <aside className={menu ? "sidebar open" : "sidebar"}>
        <a className="brand" href="#" onClick={() => go("Inicio")}>
          <span className="brand-mark">
            <Activity size={23} />
          </span>
          pulse<span className="brand-dot">.</span>
        </a>
        <div className="workspace-name">
          <span className="avatar">FM</span>
          <div>
            Mi espacio personal<small>Trading & patrimonio</small>
          </div>
        </div>
        <span className="nav-label">TU ESPACIO</span>
        <nav aria-label="Navegación principal">
          {pages.map((p) => (
            <button
              key={p.name}
              className={page === p.name ? "nav-item active" : "nav-item"}
              onClick={() => go(p.name)}
              aria-current={page === p.name ? "page" : undefined}
            >
              <p.icon size={18} />
              {p.name}
              {p.name === "Trading" && <span className="nav-count">2</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="budget-mini">
            <span>Presupuesto compartido de IA</span>
            <strong>
              USD {data?.budget.remaining_usd || "5.00"}{" "}
              <small>restantes estimados</small>
            </strong>
            <progress
              max="5"
              value={
                data
                  ? Number(data.budget.spent_usd) +
                    Number(data.budget.reserved_usd)
                  : 0
              }
            />
            <small>USD 5 totales · sin renovación</small>
          </div>
          <p>
            <span className="status-dot" />
            Uso local · ejecución manual
          </p>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <button
            className="icon-button mobile-menu"
            aria-label="Abrir navegación"
            onClick={() => setMenu(!menu)}
          >
            <Menu size={20} />
          </button>
          <span className="breadcrumb">
            Mi espacio <span>/</span> <b>{page}</b>
          </span>
          <div className="top-actions">
            <label className="workspace-select">
              <FlaskConical size={15} />
              <select
                aria-label="Espacio de datos"
                value={workspace}
                onChange={(e) => switchWorkspace(e.target.value)}
              >
                <option value="demo">Demo</option>
                <option value="personal">Personal</option>
              </select>
            </label>
            <button
              className="icon-button"
              aria-label="Cambiar tema"
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            >
              {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
            </button>
            <button
              className="icon-button notification-button"
              aria-label="Notificaciones internas"
              onClick={() => setNotifications(!notifications)}
            >
              <Bell size={18} />
              {!!data?.notification.length && <i />}
            </button>
          </div>
        </header>
        <main>
          <div className="page-title">
            <div>
              <div className="eyebrow">
                PULSE /{" "}
                {page === "Inicio" ? "VISIÓN GENERAL" : page.toUpperCase()}
              </div>
              <h1>
                {page === "Inicio" ? "Cada decisión, con perspectiva." : page}
              </h1>
              <p>
                {page === "Inicio"
                  ? "Tu trading y tus inversiones, en un mismo lugar."
                  : page === "Trading"
                    ? "Observá el mercado. Registrá tus decisiones. Vos ejecutás."
                    : page === "Mis inversiones"
                      ? "El registro de tu patrimonio, con contexto y trazabilidad."
                      : page === "Plan mensual"
                        ? "Un plan que empieza por tus objetivos, sin promesas."
                        : "Transparencia y control para tu espacio personal."}
              </p>
            </div>
            <button
              className="secondary"
              disabled={busy}
              onClick={() => action(load)}
            >
              <RefreshCw size={15} />
              Actualizar
            </button>
          </div>
          <div className={`mode-banner ${workspace === "demo" ? "demo" : ""}`}>
            <FlaskConical size={18} />
            <div>
              <strong>
                {workspace === "demo"
                  ? "Estás explorando la demo"
                  : "Espacio personal · registros manuales"}
              </strong>
              <span>
                {workspace === "demo"
                  ? "Todos los precios, ratios, saldos y resultados son ficticios. Los cambios se guardan solo en demo."
                  : "No se envían órdenes. Las alertas no son protecciones colocadas en un exchange."}
              </span>
            </div>
            {workspace === "demo" && (
              <button onClick={() => switchWorkspace("personal")}>
                Ir a mi espacio <ArrowUpRight size={15} />
              </button>
            )}
          </div>
          {error && (
            <div role="alert" className="error global-error">
              {error}
              <button onClick={() => void load()}>Reintentar</button>
            </div>
          )}
          {message && (
            <div className="notice" role="status">
              {message}
            </div>
          )}
          {notifications && (
            <Panel title="Notificaciones internas">
              <button
                className="icon-button"
                aria-label="Cerrar notificaciones"
                onClick={() => setNotifications(false)}
              >
                <X size={18} />
              </button>
              {data?.notification.length ? (
                data.notification
                  .slice()
                  .reverse()
                  .slice(0, 20)
                  .map((n) => (
                    <div className="event" key={String(n.id)}>
                      <Bell size={16} />
                      <div>
                        {String(n.message)}
                        <small>
                          {date(n.created_at)} · {n.demo ? "DEMO" : "Personal"}
                        </small>
                      </div>
                    </div>
                  ))
              ) : (
                <Empty>
                  Sin notificaciones todavía. El worker debe estar activo.
                </Empty>
              )}
            </Panel>
          )}
          {!data ? (
            <div className="loading" role="status">
              {error
                ? "No se pudo cargar la aplicación. Verificá que la API esté iniciada."
                : "Cargando tu espacio…"}
            </div>
          ) : (
            <>
              {page === "Inicio" && (
                <>
                  <div className="metrics">
                    <Metric
                      label="Patrimonio invertido conocido"
                      value={money(data.portfolio.known_value, reference)}
                      note={
                        data.portfolio.incomplete
                          ? "Valuación parcial · faltan precios o cambios"
                          : "Según últimas cotizaciones registradas"
                      }
                    />
                    <Metric
                      label="Posiciones en simulación"
                      value={String(
                        data.positions.filter(
                          (p) =>
                            p.mode === "simulation" && Number(p.quantity) > 0,
                        ).length,
                      )}
                      note="Separadas del trading manual y la cartera"
                    />
                    <Metric
                      label="Objetivos activos"
                      value={String(data.goal.length)}
                      note="Aportes previstos, sin inversión automática"
                    />
                    <Metric
                      label="Saldo estimado de IA"
                      value={`USD ${data.budget.remaining_usd}`}
                      note="Compartido · umbral de nuevas llamadas USD 4,50"
                      accent
                    />
                  </div>
                  <div className="dashboard-grid">
                    <Panel
                      title="El pulso del mercado"
                      note="BTC / ETH · 15 min"
                    >
                      <div className="market-tabs">
                        {data.markets.map((m) => (
                          <div key={m.symbol}>
                            <span className="coin">
                              {m.symbol === "BTCUSDT" ? "₿" : "Ξ"}
                            </span>
                            <div>
                              <b>{m.symbol.replace("USDT", "")}</b>
                              <strong>
                                {money(m.indicators.price, "USDT")}
                              </strong>
                            </div>
                            <span className="tag">
                              {m.stale
                                ? "Atrasado"
                                : workspace === "demo"
                                  ? "Sintético"
                                  : "Público"}
                            </span>
                          </div>
                        ))}
                      </div>
                      {data.markets[0] ? (
                        <>
                          <Chart
                            values={data.markets[0].series.map((p) =>
                              Number(p.close),
                            )}
                            label="Precio BTC; serie demo si el espacio es demo"
                          />
                          <div className="chart-caption">
                            <span>Últimas 60 velas cerradas</span>
                            <span>
                              Fuente:{" "}
                              {workspace === "demo"
                                ? "datos sintéticos"
                                : "Binance público"}
                            </span>
                          </div>
                        </>
                      ) : (
                        <Empty>
                          Sin datos de mercado. Habilitá la fuente pública o
                          explorá demo.
                        </Empty>
                      )}
                      <div className="panel-footer">
                        <span className="muted">
                          Sin señales de IA nuevas por defecto
                        </span>
                        <button
                          className="text-button"
                          onClick={() => go("Trading")}
                        >
                          Abrir trading <ArrowUpRight size={15} />
                        </button>
                      </div>
                    </Panel>
                    <Panel title="Tu próximo paso" note="PLANIFICACIÓN">
                      <div className="next-step">
                        <span className="round-icon">
                          <Layers3 size={24} />
                        </span>
                        <h2>Hacé espacio para tus objetivos.</h2>
                        <p>
                          Revisá gastos y compromisos antes de elegir cuánto
                          aportar este mes.
                        </p>
                        <button
                          className="primary"
                          onClick={() => go("Plan mensual")}
                        >
                          Preparar mi plan <ArrowUpRight size={16} />
                        </button>
                      </div>
                      <div className="goal-list">
                        {data.goal.map((g) => (
                          <div key={String(g.id)}>
                            <b>{String(g.name)}</b>
                            <small>
                              {money(g.monthly, String(g.currency))} / mes ·{" "}
                              {String(g.horizon_months)} meses
                            </small>
                          </div>
                        ))}
                      </div>
                    </Panel>
                    <Panel
                      title="Cartera a largo plazo"
                      note="SEPARADA DE TRADING"
                    >
                      <Holdings data={data} />
                      <button
                        className="text-button"
                        onClick={() => go("Mis inversiones")}
                      >
                        Ver mis inversiones <ArrowUpRight size={15} />
                      </button>
                    </Panel>
                    <Panel title="Actividad reciente">
                      <Table
                        columns={columns([
                          ["type", "Movimiento"],
                          ["account", "Cuenta"],
                          ["amount", "Importe / ejecución"],
                          ["currency", "Moneda"],
                        ])}
                        rows={data.movements
                          .slice(-5)
                          .reverse()
                          .map((r) => ({
                            ...r,
                            amount: [
                              "buy",
                              "sell",
                              "subscription",
                              "redemption",
                              "split",
                            ].includes(String(r.type))
                              ? `Cantidad ${r.quantity} · precio ${r.price}`
                              : money(r.amount),
                          }))}
                      />
                    </Panel>
                  </div>
                </>
              )}
              {page === "Trading" && (
                <>
                  <div className="toolbar">
                    <div className="segmented">
                      {["simulation", "manual"].map((mode) => (
                        <button
                          key={mode}
                          aria-pressed={tradeMode === mode}
                          className={tradeMode === mode ? "selected" : ""}
                          onClick={() => setTradeMode(mode)}
                        >
                          {mode === "simulation"
                            ? "Simulación"
                            : "Seguimiento manual"}
                        </button>
                      ))}
                    </div>
                    <button
                      className="secondary"
                      disabled={busy}
                      onClick={() =>
                        action(() => request("market/refresh", workspace, {}))
                      }
                    >
                      Actualizar mercado
                    </button>
                    <button
                      className="primary"
                      disabled={busy || workspace === "demo"}
                      onClick={() => ai("trading")}
                    >
                      Solicitar análisis IA
                    </button>
                  </div>
                  <p className="muted">
                    Reglas de tendencia = hipótesis de estrategia. Candidato
                    determinista no equivale a señal de IA. La IA puede indicar
                    esperar.
                  </p>
                  <div className="two-columns">
                    {data.markets.map((m) => (
                      <Panel
                        key={m.symbol}
                        title={m.symbol}
                        note={
                          m.stale
                            ? "DATOS ATRASADOS · BLOQUEADO"
                            : m.demo
                              ? "DEMO"
                              : "BINANCE PÚBLICO"
                        }
                      >
                        <div className="price-big">
                          {money(m.indicators.price, "USDT")}
                        </div>
                        <Chart
                          values={m.series.map((p) => Number(p.close))}
                          label={`Serie ${m.symbol}`}
                        />
                        <div className="indicator-grid">
                          {Object.entries(m.indicators)
                            .filter(([k]) => k !== "price")
                            .map(([k, v]) => (
                              <div key={k}>
                                <small>{k}</small>
                                <b>{money(v)}</b>
                              </div>
                            ))}
                        </div>
                        <p className="muted">
                          Vela: {date(m.as_of)} ·{" "}
                          {m.candidate
                            ? "Candidato pendiente"
                            : "Sin candidato de entrada"}
                          <br />
                          Fuente: {m.source}
                        </p>
                      </Panel>
                    ))}
                  </div>
                  <Panel title="Señales validadas">
                    {data.signals.length ? (
                      <Table
                        columns={columns([
                          ["symbol", "Activo"],
                          ["action", "Acción"],
                          ["mode", "Cartera"],
                          ["valid_until", "Vigencia local"],
                          ["expired", "Vencida"],
                          ["rationale", "Motivo"],
                        ])}
                        rows={data.signals}
                      />
                    ) : (
                      <Empty>
                        Sin análisis nuevo de IA. Los indicadores y las alertas
                        funcionan sin consumir presupuesto.
                      </Empty>
                    )}
                  </Panel>
                  <Panel
                    title={`Posiciones · ${tradeMode === "simulation" ? "simuladas" : "manuales"}`}
                    note="Resultados en USDT"
                  >
                    <Table
                      columns={columns([
                        ["symbol", "Activo"],
                        ["quantity", "Cantidad"],
                        ["cost", "Costo neto"],
                        ["realized", "Realizado neto"],
                        ["unrealized", "No realizado estimado"],
                        ["stop", "Stop"],
                        ["target", "Objetivo"],
                      ])}
                      rows={data.positions.filter((p) => p.mode === tradeMode)}
                    />
                    <p className="muted">
                      El no realizado usa el último cierre disponible y no
                      descuenta costos futuros de salida. Un cruce de stop
                      genera una alerta, nunca una venta.
                    </p>
                  </Panel>
                  <div className="two-columns">
                    <TradeForm save={save} />
                    <div>
                      <Form
                        title="Calcular tamaño orientativo"
                        fields={[
                          {
                            name: "symbol",
                            label: "Activo",
                            options: options(["BTCUSDT", "ETHUSDT"]),
                          },
                          {
                            name: "entry",
                            label: "Precio de entrada",
                            type: "number",
                            value: 60000,
                          },
                          {
                            name: "stop",
                            label: "Stop",
                            type: "number",
                            value: 57000,
                          },
                        ]}
                        onSubmit={async (b) => {
                          const r = await request<Row>(
                            `trading/size?symbol=${b.symbol}&entry=${b.entry}&stop=${b.stop}&mode=${tradeMode}`,
                            workspace,
                          );
                          setMessage(
                            `Cantidad propuesta: ${r.quantity}. ${r.warning}`,
                          );
                        }}
                        submit="Calcular sin IA"
                      />
                      <Panel title="Ejecuciones y correcciones">
                        <ExecutionLog rows={data.trades} save={save} />
                      </Panel>
                    </div>
                  </div>
                </>
              )}
              {page === "Mis inversiones" && (
                <>
                  <div className="toolbar">
                    <div className="segmented">
                      {[
                        "Cartera",
                        "Registrar",
                        "Importar CSV",
                        "Movimientos",
                      ].map((t) => (
                        <button
                          key={t}
                          className={tab === t ? "selected" : ""}
                          onClick={() => setTab(t)}
                        >
                          {t}
                        </button>
                      ))}
                    </div>
                    <label className="inline-label">
                      Referencia
                      <select
                        aria-label="Moneda de referencia"
                        value={reference}
                        onChange={(e) => setReference(e.target.value)}
                      >
                        {["USD", "ARS", "USDT"].map((c) => (
                          <option key={c}>{c}</option>
                        ))}
                      </select>
                    </label>
                    <a
                      className="secondary"
                      href={`/api/export/portfolio?workspace=${workspace}`}
                    >
                      <ArrowDownToLine size={15} />
                      Exportar cartera
                    </a>
                  </div>
                  {tab === "Cartera" && (
                    <>
                      <div className="metrics">
                        <Metric
                          label="Valuación conocida"
                          value={money(data.portfolio.known_value, reference)}
                          note={
                            data.portfolio.incomplete
                              ? "INCOMPLETA · faltan datos"
                              : "Últimos precios manuales registrados"
                          }
                        />
                        <Metric
                          label="Instrumentos registrados"
                          value={String(data.instrument.length)}
                          note="Identificados por mercado, clase y moneda"
                        />
                        <Metric
                          label="Tenencias"
                          value={String(
                            data.portfolio.holdings.filter(
                              (h) => Number(h.quantity) > 0,
                            ).length,
                          )}
                          note="Costo promedio por cuenta e instrumento"
                        />
                      </div>
                      <Panel title="Mis tenencias">
                        <Holdings data={data} />
                        <p className="muted">{data.portfolio.methodology}</p>
                      </Panel>
                      <div className="two-columns">
                        <Panel title="Efectivo por cuenta y moneda">
                          {Object.entries(data.portfolio.cash).map(([k, v]) => (
                            <div className="key-value" key={k}>
                              <span>{k.replace("|", " · ")}</span>
                              <b>{money(v)}</b>
                            </div>
                          ))}
                          <p className="muted">
                            El efectivo se calcula desde el libro registrado;
                            saldos negativos indican movimientos faltantes o
                            descubierto informado.
                          </p>
                        </Panel>
                        <Panel title="Concentraciones conocidas">
                          {Object.entries(data.portfolio.exposures).map(
                            ([k, v]) => (
                              <div className="key-value" key={k}>
                                <span>{k}</span>
                                <b>{money(v, reference)}</b>
                              </div>
                            ),
                          )}
                          <p className="muted">
                            Datos desconocidos se muestran como tales. Un ETF y
                            un CEDEAR pueden compartir exposición subyacente.
                          </p>
                        </Panel>
                      </div>
                      <Panel title="Instrumentos y convenciones">
                        <Table
                          columns={columns([
                            ["ticker", "Ticker"],
                            ["market", "Mercado"],
                            ["type", "Clase"],
                            ["currency", "Moneda"],
                            ["quote_basis", "Precio"],
                            ["underlying", "Subyacente"],
                          ])}
                          rows={data.instrument}
                        />
                      </Panel>
                    </>
                  )}
                  {tab === "Registrar" && (
                    <InvestmentForms data={data} save={save} />
                  )}{" "}
                  {tab === "Importar CSV" && (
                    <Panel title="Importación con vista previa">
                      <p className="muted">
                        Pegá CSV con columnas:
                        at,type,account,currency,amount,instrument,quantity,price,fees,taxes,destination,note.
                        Instrumento es su ID interno, disponible en la
                        exportación. La fecha debe incluir zona horaria.
                      </p>
                      <label>
                        Contenido CSV
                        <textarea
                          className="csv-input"
                          value={csv}
                          onChange={(e) => {
                            setCsv(e.target.value);
                            setPreview(null);
                          }}
                        />
                      </label>
                      <div className="toolbar">
                        <button
                          className="secondary"
                          disabled={busy}
                          onClick={() =>
                            action(async () =>
                              setPreview(
                                await request<Row>(
                                  "import/preview",
                                  workspace,
                                  { content: csv },
                                ),
                              ),
                            )
                          }
                        >
                          Validar y previsualizar
                        </button>
                        <button
                          className="primary"
                          disabled={
                            busy ||
                            !preview ||
                            !!(preview.errors as unknown[])?.length
                          }
                          onClick={() =>
                            action(() =>
                              request("import/commit", workspace, {
                                content: csv,
                              }),
                            )
                          }
                        >
                          Importar filas válidas
                        </button>
                      </div>
                      {preview && <pre>{JSON.stringify(preview, null, 2)}</pre>}
                    </Panel>
                  )}
                  {tab === "Movimientos" && (
                    <Panel title="Libro de movimientos">
                      <a
                        className="text-button"
                        href={`/api/export/movements?workspace=${workspace}`}
                      >
                        Descargar CSV
                      </a>
                      <ExecutionLog rows={data.movements} save={save} />
                    </Panel>
                  )}
                </>
              )}
              {page === "Plan mensual" && (
                <>
                  <div className="notice">
                    Los escenarios no requieren IA. Completá el contexto
                    financiero antes de solicitar una revisión. No se asignan
                    porcentajes por defecto.
                  </div>
                  <div className="two-columns">
                    <Form
                      title="Diseñar un escenario de aporte"
                      fields={scenarioFields.map((f) => ({
                        ...f,
                        value:
                          (data.scenario?.[f.name] as
                            string | number | undefined) ?? f.value,
                      }))}
                      submit="Calcular y guardar escenario"
                      onSubmit={async (b) => {
                        const allocations: Record<string, string> = {};
                        for (const [key, label] of [
                          ["alloc_cash", "Liquidez"],
                          ["alloc_fixed", "Renta fija"],
                          ["alloc_equity", "Renta variable"],
                          ["alloc_other", "Otras categorías"],
                        ]) {
                          if (Number(b[key]) !== 0)
                            allocations[label] = String(b[key]);
                          delete b[key];
                        }
                        setScenario(
                          await request<Row>("scenario", workspace, {
                            ...b,
                            allocations,
                          }),
                        );
                        await load();
                      }}
                    />
                    <Panel title="Escenario educativo">
                      {scenario ? (
                        <>
                          <div className="metrics">
                            <Metric
                              label="Disponible después de reservas"
                              value={money(scenario.available)}
                            />
                            <Metric
                              label="Aportes acumulados"
                              value={money(scenario.contributions)}
                            />
                            <Metric
                              label="Rendimiento hipotético"
                              value={money(scenario.hypothetical_return)}
                            />
                          </div>
                          <Chart
                            values={(
                              scenario.points as { value: string }[]
                            ).map((p) => Number(p.value))}
                            label="Capital hipotético por mes, puede incluir pérdidas"
                          />
                          <p className="muted">{String(scenario.warning)}</p>
                          <p>
                            Sin asignar / no invertido:{" "}
                            {money(scenario.unallocated)}
                          </p>
                          <Table
                            columns={columns([
                              ["category", "Categoría elegida"],
                              ["amount", "Aporte propuesto"],
                            ])}
                            rows={Object.entries(
                              scenario.allocations as Record<string, string>,
                            ).map(([category, amount]) => ({
                              category,
                              amount: money(
                                amount,
                                String(data.scenario?.currency || ""),
                              ),
                            }))}
                          />
                          <p className="muted">
                            Distribución elegida por vos, sin sugerencia
                            automática. Todo en cero permite explorar sin
                            asignación.
                          </p>
                          <h3>Distribución actual conocida</h3>
                          <Table
                            columns={columns([
                              ["category", "Clase registrada"],
                              ["amount", "Valuación actual conocida"],
                            ])}
                            rows={Object.entries(data.portfolio.exposures)
                              .filter(([k]) => k.startsWith("type:"))
                              .map(([category, amount]) => ({
                                category: category.replace("type: ", ""),
                                amount: money(amount, reference),
                              }))}
                          />
                          <p className="muted">
                            La comparación usa las monedas indicadas; no suma
                            importes de monedas distintas. Valuación actual{" "}
                            {data.portfolio.incomplete
                              ? "parcial"
                              : "según datos registrados"}
                            ; un fondo puede contener varias categorías.
                          </p>
                        </>
                      ) : (
                        <Empty>
                          Elegí el aporte y una tasa hipotética. Probá también
                          tasas negativas para explorar pérdidas.
                        </Empty>
                      )}
                      <button
                        className="secondary"
                        disabled={busy || workspace === "demo"}
                        onClick={() => ai("planning")}
                      >
                        Solicitar revisión mensual IA
                      </button>
                      <p className="muted">
                        Máximo una revisión guardada al mes. Categorías
                        educativas sin fuentes de instrumentos verificadas.
                      </p>
                      {data.review.map((r) => (
                        <pre key={String(r.id)}>
                          {JSON.stringify(r.result, null, 2)}
                        </pre>
                      ))}
                    </Panel>
                  </div>
                  <Panel title="Objetivos">
                    <Table
                      columns={columns([
                        ["name", "Objetivo"],
                        ["currency", "Moneda"],
                        ["target", "Meta"],
                        ["monthly", "Aporte mensual"],
                        ["horizon_months", "Meses"],
                        ["priority", "Prioridad"],
                      ])}
                      rows={data.goal}
                    />
                  </Panel>
                  <ProfileForm data={data} save={save} />
                  <InvestmentForms data={data} save={save} />
                </>
              )}
              {page === "Riesgo" && (
                <div className="two-columns">
                  <Form
                    key={workspace}
                    title="Parámetros de simulación y tamaño"
                    onSubmit={(b) => save("risk", b)}
                    fields={[
                      {
                        name: "capital",
                        label: "Capital de referencia USDT",
                        type: "number",
                        value: String(data.risk.capital),
                      },
                      {
                        name: "risk_pct",
                        label: "Riesgo por propuesta (%) · máximo 2",
                        type: "number",
                        value: String(data.risk.risk_pct),
                      },
                      {
                        name: "max_exposure_pct",
                        label: "Exposición propuesta máxima (%)",
                        type: "number",
                        value: String(data.risk.max_exposure_pct),
                      },
                      {
                        name: "fee_bps",
                        label: "Comisión por lado (puntos básicos)",
                        type: "number",
                        value: String(data.risk.fee_bps),
                      },
                      {
                        name: "slippage_bps",
                        label: "Deslizamiento por lado (puntos básicos)",
                        type: "number",
                        value: String(data.risk.slippage_bps),
                      },
                      {
                        name: "paused",
                        label: "Pausar nuevas señales de entrada",
                        type: "checkbox",
                        value: Boolean(data.risk.paused),
                      },
                    ]}
                  />
                  <Panel title="Protecciones y límites">
                    <div className="event">
                      <ShieldCheck />
                      <div>
                        Sin órdenes reales
                        <small>
                          Spot long únicamente · sin claves privadas
                        </small>
                      </div>
                    </div>
                    <div className="event">
                      <Activity />
                      <div>
                        Seguimiento determinista
                        <small>
                          Worker cada 30 segundos por defecto; latencia más red,
                          fallas y tiempo de respuesta. No garantiza ejecución
                          al precio del stop.
                        </small>
                      </div>
                    </div>
                    <p className="muted">
                      Pausar entradas o agotar la IA no detiene el monitoreo. Si
                      la fuente pública está desactivada, no hay protección con
                      precio real. Mantener el equipo y el worker encendidos.
                    </p>
                    <button
                      className="secondary"
                      onClick={() =>
                        action(async () => {
                          const h = await request<Row>("health", workspace);
                          setMessage(JSON.stringify(h));
                        })
                      }
                    >
                      Verificar salud del worker
                    </button>
                  </Panel>
                </div>
              )}
              {page === "Integraciones" && (
                <>
                  <div className="two-columns">
                    <Panel title="Binance Spot · datos públicos">
                      <span className="tag">
                        {data.integrations.public_market_enabled
                          ? "Habilitado en backend"
                          : "Desactivado"}
                      </span>
                      <p>
                        Solo precios, velas cerradas y reglas oficiales de
                        BTCUSDT / ETHUSDT. No solicita claves privadas ni
                        permite operar.
                      </p>
                      <p className="muted">
                        Conexión real sujeta a disponibilidad. El estado
                        habilitado no confirma conectividad; actualizar mercado
                        comprueba la fuente.
                      </p>
                      <button
                        className="secondary"
                        onClick={() =>
                          action(() => request("market/refresh", workspace, {}))
                        }
                      >
                        Comprobar / actualizar datos
                      </button>
                    </Panel>
                    <Panel title="OpenAI · presupuesto compartido">
                      <span className="tag">
                        {data.integrations.ai_enabled
                          ? "Habilitado por configuración"
                          : "Desactivado"}
                      </span>
                      <p>Modelo: {data.integrations.ai_model}</p>
                      <p>Tarifas verificadas: {data.integrations.rate_date}</p>
                      <p className="muted">
                        No se realizan llamadas desde esta pantalla. Configurar
                        credenciales y tarifas en el backend.
                      </p>
                    </Panel>
                    <Panel title="Broker y cotizaciones">
                      <p>{data.integrations.broker}</p>
                      <p className="muted">
                        Precios, ratios y referencias cambiarias con fuente y
                        fecha. Sin scraping ni endpoints de broker inventados.
                      </p>
                    </Panel>
                    <Panel title="Notificaciones">
                      <p>{data.integrations.telegram}</p>
                      <p>
                        Recordatorio mensual:{" "}
                        {data.integrations.reminder
                          ? "Activado (requiere worker)"
                          : "Desactivado"}
                      </p>
                      <p className="muted">
                        Solo alertas internas. Ningún mensaje externo enviado.
                      </p>
                    </Panel>
                  </div>
                  <Panel title="Exportación y auditoría">
                    <a
                      className="secondary"
                      href={`/api/export/backup?workspace=${workspace}`}
                    >
                      <ArrowDownToLine size={15} />
                      Exportar registros JSON
                    </a>
                    <p className="muted">
                      Esta exportación de espacio no reemplaza el backup de base
                      completa: el contador global de IA se conserva en la base
                      de datos.
                    </p>
                    <Table
                      columns={columns([
                        ["created_at", "Fecha"],
                        ["action", "Acción"],
                        ["detail", "Detalle"],
                      ])}
                      rows={data.audit.slice(-30).reverse()}
                    />
                  </Panel>
                </>
              )}
              {page === "Presupuesto IA" && (
                <>
                  <div className="metrics">
                    <Metric
                      label="Presupuesto total, sin renovación"
                      value="USD 5,00"
                    />
                    <Metric
                      label="Consumo estimado"
                      value={`USD ${data.budget.spent_usd}`}
                    />
                    <Metric
                      label="Reservado / en curso"
                      value={`USD ${data.budget.reserved_usd}`}
                    />
                    <Metric
                      label="Saldo estimado"
                      value={`USD ${data.budget.remaining_usd}`}
                      accent
                    />
                  </div>
                  <Panel
                    title="Un único límite para los dos módulos"
                    note={
                      data.budget.blocked
                        ? "BLOQUEADO"
                        : "NUEVAS LLAMADAS HASTA USD 4,50"
                    }
                  >
                    <progress
                      className="large-progress"
                      max="5"
                      value={
                        Number(data.budget.spent_usd) +
                        Number(data.budget.reserved_usd)
                      }
                    />
                    <div className="two-columns">
                      <Metric
                        label="Trading"
                        value={`USD ${data.budget.modules.trading}`}
                      />
                      <Metric
                        label="Planificación"
                        value={`USD ${data.budget.modules.planning}`}
                      />
                    </div>
                    <p className="muted">{data.budget.limitation}</p>
                    <p className="muted">
                      Duración: sin datos suficientes para proyectar.
                      Alojamiento, datos, comisiones y capital invertido no
                      están incluidos en este contador.
                    </p>
                  </Panel>
                  <Panel title="Historial de uso y reservas">
                    <Table
                      columns={columns([
                        ["at", "Fecha"],
                        ["module", "Módulo"],
                        ["status", "Estado"],
                        ["cost_micro_usd", "Costo (micro USD)"],
                        ["reserved_micro_usd", "Reserva (micro USD)"],
                        ["detail", "Modelo, tarifas y tokens"],
                      ])}
                      rows={data.budget.usage}
                    />
                  </Panel>
                </>
              )}
            </>
          )}
          <footer className="footer">
            <span>
              <span className="status-dot" />
              Pulse · decisiones informadas, ejecución manual
            </span>
            <span>
              America/Argentina/Buenos_Aires · sin promesas de rentabilidad
            </span>
          </footer>
        </main>
      </div>
    </div>
  );
}
function Holdings({ data }: { data: State }) {
  return (
    <>
      {data.portfolio.incomplete && (
        <p className="warning">
          Valuación incompleta: faltan precios o tipos de cambio explícitos.
        </p>
      )}
      <Table
        columns={columns([
          ["ticker", "Instrumento"],
          ["account", "Cuenta"],
          ["quantity", "Cantidad / VN"],
          ["cost", "Costo neto"],
          ["value", "Última valuación"],
          ["realized", "Realizado neto"],
          ["unrealized", "No realizado"],
          ["source", "Fuente / fecha"],
        ])}
        rows={data.portfolio.holdings.map((h) => ({
          ...h,
          ticker: `${h.metadata.ticker} · ${h.metadata.market} · ${h.metadata.currency}`,
          value: money(h.value, h.metadata.currency),
          unrealized: money(h.unrealized, h.metadata.currency),
          source: h.price
            ? `${h.price.source} · ${date(h.price.at)}`
            : "Falta cotización",
        }))}
      />
    </>
  );
}
function ExecutionLog({
  rows,
  save,
}: {
  rows: Row[];
  save: (path: string, body: Row) => Promise<void>;
}) {
  const [reason, setReason] = useState("");
  return (
    <>
      <Table
        columns={columns([
          ["id", "ID"],
          ["at", "Fecha"],
          ["type", "Tipo"],
          ["side", "Lado"],
          ["account", "Cuenta"],
          ["symbol", "Activo"],
          ["instrument", "Instrumento"],
          ["amount", "Importe"],
          ["quantity", "Cantidad"],
          ["price", "Precio"],
          ["currency", "Moneda"],
        ])}
        rows={rows.slice().reverse()}
      />
      {rows.length > 0 && (
        <Form
          title="Anular un registro con trazabilidad"
          fields={[
            {
              name: "id",
              label: "Registro a corregir",
              options: rows.map((r) => ({
                value: String(r.id),
                label: `${String(r.type || r.side)} · ${date(r.at)} · ${String(r.quantity || r.amount)}`,
              })),
            },
            { name: "reason", label: "Motivo (mínimo 5 caracteres)" },
          ]}
          submit="Registrar anulación"
          onSubmit={async (b) => {
            await save(`correct/${b.id}`, { reason: b.reason });
            setReason(
              "Anulación registrada. Cargá el movimiento correcto; el original queda en auditoría.",
            );
          }}
        />
      )}
      {reason && <p role="status">{reason}</p>}
    </>
  );
}

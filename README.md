# Pulse · Trading e inversiones personales

Aplicación local en español con dos módulos independientes, demo reproducible y registro persistente. **No envía órdenes**, no maneja claves privadas de Binance y no promete resultados. La IA paga y los mensajes externos están desactivados por defecto. Presupuesto de IA: **USD 5 totales compartidos**, sin recarga ni renovación automática, con umbral de nuevas llamadas de USD 4,50.

También desplegada con acceso privado en **https://tradingfm-three.vercel.app**, con Next.js, FastAPI y PostgreSQL dedicado de Neon en plan gratuito. Acceso, configuración y límites de monitoreo en [HOSTING.md](HOSTING.md). El worker continuo no está activado en la nube; la aplicación muestra el heartbeat real.

## Inicio rápido en este equipo (PowerShell)

Requisitos: Node 24, `uv` y Python 3.13 (uv puede instalarlo). Las dependencias ya se instalaron durante la implementación.

```powershell
cd C:\Users\fede\Documents\tradingfm\trading-investments-assistant
powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

Abrir **http://127.0.0.1:3000**. API/OpenAPI: http://127.0.0.1:8000/docs. El script inicia API, worker e interfaz en segundo plano, limitados a loopback. Los logs están en `.local/`. No requiere claves. Para una instalación limpia:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1 -Install
```

Para detener los procesos que inició ese script:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\stop.ps1
```

El script crea `.env` desde `.env.example` solo si no existe. No sobrescribe configuración ni resetea datos. Si un puerto está ocupado, no inicia otro proceso encima.

## Inicio manual, tres terminales

Preparación, desde la raíz:

```powershell
Copy-Item .env.example .env
uv venv .venv --python 3.13
uv pip install --python .venv/Scripts/python.exe -r backend/requirements.lock.txt
cd frontend
npm.cmd ci
npm.cmd run build
cd ../backend
../.venv/Scripts/python.exe -m alembic upgrade head
```

No repetir `Copy-Item` sobre una configuración propia existente. API, desde `backend`:

```powershell
../.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Worker, desde `backend`, en otra terminal:

```powershell
../.venv/Scripts/python.exe -m app.worker
```

Interfaz, desde `frontend`, en otra terminal:

```powershell
npm.cmd run start
```

Para desarrollo: `npm.cmd run dev` en lugar de `start`. Ctrl+C detiene cada servicio manual. En macOS/Linux, crear el entorno con uv y usar `.venv/bin/python`, `npm` en vez de `npm.cmd`; los scripts PowerShell de gestión son específicos de Windows.

## PostgreSQL y Docker Compose

```powershell
cd C:\Users\fede\Documents\tradingfm\trading-investments-assistant
# Crear .env solo si aún no existe:
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps
docker compose logs --tail 100 backend worker frontend
```

Debe estar iniciado el motor de Docker Desktop. Compose usa PostgreSQL 17 con volumen `pulse_data`, ejecuta Alembic antes de la API y espera health checks. Los puertos publicados se limitan a `127.0.0.1`. **No ejecutar `docker compose down -v`** sobre datos que quieras conservar. `docker compose down` conserva el volumen.

La ejecución local sin Docker usa SQLite, con las mismas entidades, migraciones y control atómico. SQLite y PostgreSQL son bases independientes: cambiar `DATABASE_URL` no migra tus registros automáticamente. Esta entrega se verificó localmente en SQLite; ver `VERIFICATION.md` para el alcance de la verificación de PostgreSQL/Compose.

## Primer recorrido sin credenciales

1. **Demo:** muestra precios sintéticos, un CEDEAR de ejemplo, efectivo y posición simulada. Todo está identificado como ficticio. Podés registrar y corregir datos de práctica.
2. **Personal:** empieza vacío, sin cotizaciones inventadas. El selector superior cambia de espacio. El presupuesto de IA sigue siendo único para toda la aplicación.
3. **Mis inversiones → Registrar:** primero agregá el instrumento correcto, incluyendo mercado, moneda y convención. Después cargá ingresos, gastos, aportes, compras/ventas, suscripciones/rescates, dividendos, intereses, amortizaciones y cargos. Para transferir dinero, dejá instrumento vacío; para transferir tenencias, indicá instrumento, cantidad y cuenta destino.
4. **Cotizaciones:** agregá fuente y fecha. Para una valuación total manual de un bono con convención desconocida, seleccioná esa opción e indicá la cuenta a la que corresponde. La valuación no se duplica entre cuentas.
5. **CEDEARs:** guardá certificados por un subyacente, fuente y fecha efectiva. Un cambio de ratio no reescribe el historial ni modifica cantidades. Si hubo ajuste de cantidad, registrá también un split con su multiplicador.
6. **Plan mensual:** elegí ingresos, gastos, compromisos, reserva, aporte y horizonte. Los números iniciales del formulario son un escenario editable, no una inferencia sobre tu situación. Podés distribuir el aporte entre categorías: los porcentajes deben sumar 100%; todo en cero deja la asignación sin definir. Probá tasas negativas. Guardá objetivos y el contexto financiero antes de pedir una revisión IA.
7. **Trading:** seleccioná simulación o seguimiento manual. Registrar una ejecución informa una compra/venta ficticia o una que ya hiciste. No acepta automáticamente una señal como compra real. Salidas parciales reducen cantidad y costo promedio. Stop/objetivo generan alertas; no cierran la posición manual.
8. **Correcciones:** anular con motivo y volver a cargar el registro correcto. Se conserva el original en auditoría. Una corrección que produciría una posición corta se rechaza.

CSV: primero vista previa, luego importar; máximo 500 filas, importación atómica y deduplicación exacta. Encabezados compatibles con la exportación de movimientos. `instrument` debe ser el ID local del instrumento, que aparece en el CSV de cartera. Fechas ISO con zona horaria, decimales con punto. Las filas deben poder reproducirse cronológicamente sin ventas por encima de la tenencia. Las exportaciones de CSV neutralizan fórmulas en etiquetas de texto.

## Variables de entorno

Se leen en backend desde `../.env` (iniciar backend desde su directorio). No poner secretos en variables `NEXT_PUBLIC_*`.

| Variable | Valor inicial / función |
| --- | --- |
| `DATABASE_URL` | `sqlite:///./pulse.db`; Compose lo reemplaza por PostgreSQL |
| `POSTGRES_PASSWORD` | Solo Docker; cambiar la contraseña de ejemplo antes de guardar datos sensibles |
| `API_TOKEN` | Vacío genera token de sesión local al iniciar; puede fijarse un secreto aleatorio |
| `PUBLIC_MARKET_ENABLED` | `false`; `true` permite datos públicos de Binance, sin operar |
| `PROTECTION_SECONDS` | `30`; mínimo efectivo 5 s, más red, procesamiento y fallas |
| `MONTHLY_REMINDER` | `false`; recordatorio interno mensual, requiere worker activo |
| `AI_ENABLED` | `false`; habilitación explícita, además de credenciales y tarifas válidas |
| `OPENAI_API_KEY` | Solo backend; no se escribe ni se muestra en logs/interfaz |
| `OPENAI_MODEL` | Sin valor inicial; modelo que soporte Responses y salida estructurada |
| `AI_INPUT_PER_MILLION` | USD por millón de tokens de entrada, verificado para ese modelo |
| `AI_OUTPUT_PER_MILLION` | USD por millón de tokens de salida, incluidos razonamiento cuando corresponda |
| `AI_RATE_SOURCE` | Debe ser `https://openai.com/api/pricing/` |
| `AI_RATE_DATE` | Fecha ISO de comprobación manual; máximo 30 días de antigüedad |
| `AI_MAX_OUTPUT_TOKENS` | `1200`; rango permitido 128–2000 |
| `AI_MAX_INPUT_BYTES` | `12000`; cota conservadora de entrada incluyendo esquema y margen; rango 1000–20000 |
| `TELEGRAM_ENABLED` | `false`; transporte opcional |
| `TELEGRAM_EXTERNAL_AUTHORIZED` | `false`; requiere autorización explícita del usuario antes de cambiarlo |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Backend solamente; sin valores por defecto |
| `API_URL` | Solo proceso Next; proxy al backend, por defecto `http://127.0.0.1:8000` |

Reiniciar API y worker tras cambiar `.env`. Con IA desactivada no se crea ninguna llamada al proveedor. Habilitar datos públicos no habilita IA. El worker **no llama a IA automáticamente**: detecta candidatos y cambios para revisión; la solicitud agrupada de BTC/ETH se hace desde Trading. La revisión mensual se solicita desde Plan mensual, como máximo una revisión válida guardada por mes de Buenos Aires. No se verifican instrumentos concretos ni fiscalidad mediante la respuesta del modelo; las explicaciones se limitan a categorías y escenarios educativos.

Telegram queda desactivado. **No se enviaron mensajes de prueba.** Tras autorizar expresamente mensajes y configurar ambos interruptores, el worker puede entregar notificaciones personales (no demo). Registra el intento antes de enviar, deduplica y no reintenta entregas inciertas. Se prioriza no duplicar; un fallo puede perder una entrega. La fuente primaria de alertas sigue siendo la bandeja interna.

## Arquitectura y contratos

- `frontend/`: Next.js 16, React 19, TypeScript estricto, Tailwind 4, Lucide; componentes accesibles, claro/oscuro, adaptación móvil. Proxy `/api` al backend, sin claves en cliente.
- `backend/app/main.py`: FastAPI, validación Pydantic, rutas `/api`, token para modificaciones, comprobación de Host/Origin, rate limit local, manejo central de errores. Contrato de éxito `{success:true,data:...}`; errores de dominio `{success:false,error:{code,message}}`; errores de esquema usan el formato 422 de FastAPI.
- `schemas.py`, `finance.py`, `trading.py`: contratos y reglas de dominio. Libro de movimientos inmutable con anulaciones trazables; costo promedio por cuenta e instrumento. Imports y escrituras se serializan contra una fila de control antes de reproducir y anexar el libro.
- `db.py`, `migrations/`: SQLAlchemy y Alembic. `records` conserva entidades/eventos identificados por espacio y tipo, datos decimales serializados como cadenas, índices, claves únicas y timestamps UTC. `budget`, `usage`, `leases` son globales. Sin reset al reiniciar.
- `market.py`: adaptador público de Binance, calidad OHLCV, indicadores, reglas de pares y validación independiente de las señales.
- `budget.py`, `ai.py`: único camino de llamadas OpenAI, reserva atómica y conciliación. SDK oficial, salida Pydantic, sin herramientas pagas, búsquedas ni reintentos automáticos.
- `worker.py`: proceso separado, exclusión por lease en DB, cierre de velas cada 15 minutos, ticker para protecciones cada 30 segundos, deduplicación, vencimientos e invalidaciones EMA. No depende de IA.
- `notifications.py`: bandeja interna persistida, adaptador Telegram opcional con doble habilitación.
- `backtest.py`: baseline determinista reproducible, nunca presentado como backtest de IA.

OpenAPI en `/docs` documenta los modelos y rutas. `/api/state` es una vista resumida (últimos 100/200 registros según tipo). `/api/records/{kind}?offset=0&limit=100` pagina el historial de movimientos, ejecuciones, auditoría, notificaciones y señales. Las exportaciones incluyen el libro completo del espacio.

## Presupuesto: garantías internas y límites

- USD 5 globales, umbral conservador de nuevas llamadas USD 4,50. Importes del contador en **micro USD enteros**, redondeo de costos hacia arriba.
- Antes de acceder al SDK: limita contexto, calcula cota de entrada por bytes UTF-8 + esquema + margen y reserva toda la salida autorizada. UPDATE condicional atómico en DB impide exceder el umbral por concurrencia; máximo una llamada en curso.
- Deduplicación persistente por módulo, datos/cierre, cartera, modelo y versiones de prompt/reglas. Una consulta repetida no vuelve al proveedor. Los resultados válidos quedan en señales/revisiones para su consulta.
- Registra modelo, tarifas y fecha, tokens de entrada/salida, detalles de caché/razonamiento informados, costo estimado, reserva e identificador de respuesta. Cobra la entrada cacheada a tarifa completa como estimación conservadora.
- Timeout/rechazo técnico incierto: contabiliza la reserva completa y bloquea nuevas llamadas. Una caída del proceso con solicitud en curso mantiene la reserva y bloquea concurrencia indefinidamente. **No liberar por tiempo ni reintentar a ciegas.** Consumo superior a la reserva se registra y bloquea nuevas llamadas.
- No existe endpoint de recarga/reset/desbloqueo. Para una llamada incierta: contrastar IDs/tokens con la factura antes de cualquier intervención administrativa; conservar copia y auditoría. No borrar la base para recuperar saldo. Si se restaura un backup antiguo, desactivar IA y conciliar gasto posterior antes de volver a habilitarla.
- El contador estima, no sustituye la factura ni garantiza un tope de facturación externo ante tarifas erróneas, uso fuera de esta aplicación o diferencias del proveedor. Configurar también controles de gasto del proyecto del proveedor si están disponibles. No se configuró una cuenta ni servicio externo.
- El margen de USD 0,50 no se gasta automáticamente. No hay promesa de duración mensual ni una proyección sin consumo observado.

Costos separados: IA; servicios de datos; alojamiento; comisiones, impuestos y deslizamiento de operaciones; capital invertido. Ejecución local y demo no contratan ninguno. Datos públicos pueden estar sujetos a disponibilidad y condiciones de Binance; fuentes de inversiones/brokers requieren verificar licencia, costo y acceso antes de integrarlas.

## Fórmulas, estrategia y valuación

- EMA20/50: pandas `ewm(span=n, adjust=False)`, inicio en el primer cierre del historial disponible. RSI14 y ATR14: suavizado Wilder, semilla SMA de los primeros 14 cambios/TR; RSI plano=50. TR=max(high−low, abs(high−cierre previo), abs(low−cierre previo)). Volumen relativo=último volumen / media de los 20 anteriores, sin incluirlo.
- Solo velas cerradas 15m, contexto 1h. Rechaza series insuficientes (<60), huecos, duplicados, secuencias desordenadas, OHLCV inválido, timestamps no alineados, reloj desincronizado y última vela atrasada más de intervalo+1 minuto. Resúmenes de más de 16 minutos se marcan atrasados; fallo de actualización invalida de inmediato los anteriores.
- Candidato `trend-v1`: EMA20>EMA50 en 15m y 1h, RSI entre 45 y 68, volumen relativo≥1,1. Es una **hipótesis no validada de rentabilidad**. Stop/objetivo, invalidación de tendencia y alertas no requieren IA.
- Señal: símbolo permitido, as_of exacto del cierre, expiración dentro de esa vela+15m, precios a ≤2% del observado, tick oficial, coherencia long y objetivo que cubra costos mínimos/configurados. HOLD/EXIT requieren posición de la cartera seleccionada. Respuesta inválida se audita y nunca se convierte en entrada.
- Tamaño propuesto: menor entre capital×riesgo / (distancia al stop+costos de entrada/salida), y exposición disponible. Redondea hacia abajo al step oficial y respeta minQty/minNotional. No garantiza pérdida máxima. Los parámetros de riesgo orientan propuestas; no impiden registrar una ejecución manual ya realizada.
- Trading: costo promedio, realizado neto de comisiones informadas. Simulación aplica comisiones y deslizamiento por lado. No realizado usa último cierre, sin descontar costos futuros de salida.
- Acciones/CEDEAR/ETF/FCI: cantidad×precio por certificado/unidad. Bonos/ON por 100 nominales: VN×precio/100. Convención desconocida: importe de liquidación para movimientos y valuación total manual por cuenta. Ratio CEDEAR es histórico, explícito y no se usa como equivalencia 1:1.
- ARS, USD y USDT permanecen separados. Consolidación solo mediante un cambio directo origen→referencia con fuente, fecha y metodología; sin paridades ni triangulaciones implícitas. El total es **valor conocido de activos**, excluye efectivo y marca faltantes. Precios manuales no son necesariamente actuales: siempre revisar sus fechas.
- Aportes/retiros no son beneficio/pérdida. Transferencias no crean ingreso. Dividendos/intereses están separados en flujos del libro; compras no son pérdida. No hay rentabilidad global porcentual ni XIRR/TWR inventada para flujos en fechas distintas. El resultado por activo se mantiene en su moneda original.
- Escenarios: aporte al final de cada mes, tasa mensual=(1+tasa anual hipotética)^(1/12)−1. Aportes y rendimiento se muestran separados; tasas negativas permitidas. No incluye inflación, impuestos ni comisiones futuras; no es pronóstico. La distribución de categorías la elige el usuario, sin recomendaciones definitivas con perfil incompleto.

## Pruebas y backtest

Desde `backend`:

```powershell
../.venv/Scripts/python.exe -m pytest -q
../.venv/Scripts/python.exe -m ruff check . ../scripts
../.venv/Scripts/python.exe -m app.backtest
```

Desde `frontend`:

```powershell
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run build
npx.cmd playwright install chromium
# API e interfaz deben estar en ejecución. Estas pruebas escriben SOLO en demo.
npm.cmd run test:e2e
```

Backtest: datos sintéticos fijos, 60% desarrollo/40% evaluación con reglas fijas, sin optimización ni IA. Decisión con cierres previos; ejecución siguiente apertura; stop primero si stop y objetivo tocan la misma vela, incluye gaps, comisiones y deslizamiento. Posiciones finales se marcan descontando costos hipotéticos de salida. Resultado incluido en `backtest-demo.json`; **no evidencia una ventaja real**. Decisiones IA futuras quedan guardadas para evaluación prospectiva sin gastar en miles de llamadas históricas.

Para restaurar la demo después de practicar o probar (solo reemplaza registros demo, conserva personal y presupuesto): desde `backend`, `../.venv/Scripts/python.exe -m app.reset_demo --confirm-demo`.

## Backup y restauración

SQLite, desde la raíz (backup consistente de la base completa, incluido presupuesto):

```powershell
.venv/Scripts/python.exe scripts/backup_sqlite.py
```

Restauración SQLite: detener API/worker, conservar una copia adicional del estado actual y reemplazar `backend/pulse.db` por el backup elegido; no ejecutar sobre un proceso activo. **Desactivar IA y conciliar consumo posterior al backup** antes de habilitarla. El JSON exportado por espacio no contiene presupuesto global ni sustituye esta copia completa.

PostgreSQL, sin redirección binaria problemática de PowerShell:

```powershell
New-Item -ItemType Directory -Force backups
docker compose exec -T db pg_dump -U pulse -d pulse -f /tmp/pulse.sql
docker compose cp db:/tmp/pulse.sql ./backups/pulse.sql
```

Para restaurar en una base NUEVA, conservando la original: detener API/worker; `docker compose exec -T db createdb -U pulse pulse_restored`; `docker compose cp ./backups/pulse.sql db:/tmp/pulse-restore.sql`; `docker compose exec -T db psql -v ON_ERROR_STOP=1 -U pulse -d pulse_restored -f /tmp/pulse-restore.sql`. Apuntar API/worker a esa base, conciliar gasto posterior al backup y recién después reactivar IA. No se ejecutó ninguna restauración destructiva.

## Diagnóstico y límites reales

- Puerto ocupado: usar la instancia existente o detener su proceso correspondiente. El script `stop.ps1` solo gestiona los procesos que creó `start.ps1`.
- API no responde: revisar `.local/api.error.log`, ejecutar migración y verificar `DATABASE_URL`. Worker sin heartbeat: revisar `.local/worker.error.log` y la pantalla Riesgo. Sin worker/equipo encendido no hay monitoreo continuo.
- 403 al guardar tras reiniciar API: recargar la página (nuevo token local), o fijar `API_TOKEN`. El modo local no es autenticación multiusuario: no exponer a LAN/Internet sin autenticación real y HTTPS. El proxy y el backend asumen un único usuario confiable en el equipo.
- Datos públicos bloqueados/falla 429/418/451/desconexión: no reintenta dentro de la misma consulta, el worker vuelve en el siguiente ciclo; nuevas señales se bloquean. Verificar términos/disponibilidad regional, reloj y conectividad. No se usan fuentes alternativas inventadas.
- Cotizaciones de inversiones y ratios son manuales. No hay conexión a broker, fuente oficial automática de CEDEARs, cálculo fiscal argentino ni precios de inversiones en vivo. Son integraciones futuras que requieren revisar disponibilidad/licencia/costos.
- No se incluyen recomendación de instrumentos concretos, look-through automático de ETFs, TWR/XIRR ni valorización compleja de bonos por flujos/TIR. Se muestran las limitaciones en lugar de estimaciones engañosas.
- IA real requiere credenciales, modelo y tarifas verificadas; solo se probó con dobles de prueba. No se gastó presupuesto. Telegram no se probó contra una cuenta real ni se enviaron mensajes.
- La aplicación funciona localmente y tiene un despliegue privado en Vercel. No envía órdenes reales. La versión alojada no tiene worker continuo activo; la robustez de alertas no sustituye protecciones que el usuario configure en su exchange.

## Documentación oficial consultada

[Next.js: instalación](https://nextjs.org/docs/app/getting-started/installation), [FastAPI: contenedores](https://fastapi.tiangolo.com/deployment/docker/), [Alembic: migraciones](https://alembic.sqlalchemy.org/en/latest/tutorial.html), [OpenAI: salidas estructuradas](https://developers.openai.com/api/docs/guides/structured-outputs), [OpenAI: tarifas para verificar antes de habilitar](https://openai.com/api/pricing/), [Binance: datos de mercado](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints), [Binance: endpoint público sin trading](https://github.com/binance/binance-spot-api-docs/blob/master/faqs/market_data_only.md).

Mejoras UX futuras: conciliación visual con extractos, edición guiada de correcciones y filtros avanzados de cartera. Mejoras visuales: gráficos de composición con desglose de faltantes y vistas densas opcionales. Interacción futura: comparar lado a lado dos escenarios guardados. No condicionan los flujos locales implementados.

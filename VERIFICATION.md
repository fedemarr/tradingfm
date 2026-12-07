# Verificación local — 6 de diciembre de 2026

## Actualización: despliegue privado en Vercel

- Publicado en https://tradingfm-three.vercel.app, proyecto `fmcodes-projects/tradingfm`.
- Base PostgreSQL dedicada `tradingfm-db` de Neon, plan Free confirmado, sin activar planes pagos.
- HTTP remoto verificado: HTML autenticado 200; API sin autenticación 401; health 200; demo y personal 200.
- Escritura/lectura remotas y anulación auditada de un movimiento ficticio verificadas en demo. El espacio personal sigue vacío.
- OpenAI y Telegram desactivados. Consumo persistido USD 0 y sin reservas.
- El worker continuo NO está activo en la nube. Health informa `sin heartbeat reciente`; no se afirma monitoreo permanente.
- 26 pruebas backend pasan; TypeScript, build y prueba específica de acceso privado también pasan. El workflow completo de GitHub pasó para la revisión de despliegue.
- Las observaciones de PostgreSQL/hosting pendientes que aparecen más abajo corresponden a la primera entrega local; esta actualización registra su verificación posterior.

## Registro de la primera entrega local

## Resultado observado

Pulse ejecutado en Windows, Node 24.15.0, Python 3.13.13 y SQLite. Se inició mediante `scripts/start.ps1`, se detuvo con `scripts/stop.ps1` y se volvió a iniciar conservando la base. Interfaz disponible en http://127.0.0.1:3000 y OpenAPI en http://127.0.0.1:8000/docs. API, base y heartbeat del worker respondieron.

| Verificación ejecutada | Resultado |
| --- | --- |
| Alembic `upgrade head` sobre SQLite | Correcto; migración 0001 y fila inicial de presupuesto |
| Pytest backend | **24 aprobadas** |
| Ruff backend y scripts Python | Correcto, sin errores |
| ESLint frontend | Correcto, sin errores ni advertencias |
| TypeScript `tsc --noEmit` | Correcto, modo estricto |
| Next.js `npm run build` | Compilación de producción correcta |
| Playwright Chromium | **6 aprobadas**, escritorio y móvil emulado |
| `npm audit --audit-level=moderate` | 0 vulnerabilidades informadas |
| Backtest sintético reproducible | Ejecutado; resultado en `backtest-demo.json` |
| `docker compose config --quiet` | Configuración válida |
| Consulta pública Binance BTCUSDT | Correcta: velas cerradas 15m/1h, estado Spot y filtros oficiales |
| Consulta pública Binance ETHUSDT | Correcta: velas cerradas 15m/1h, estado Spot y filtros oficiales |
| Script de inicio/detención/reinicio | Correcto, tres procesos locales, puertos loopback |
| Backup online SQLite | Generado en `backups/`; `PRAGMA integrity_check` = `ok` |

Las consultas públicas comprobaron acceso desde este equipo durante la sesión; no garantizan disponibilidad posterior. Se mantuvo `PUBLIC_MARKET_ENABLED=false` en la configuración entregada. La demo quedó reiniciada después de las pruebas; el espacio personal quedó vacío.

## Qué cubren las pruebas

- Presupuesto global entre trading y planificación, concurrencia con ocho intentos simultáneos, umbral USD 4,50, deduplicación, conciliación, consumo superior a reserva y bloqueo por timeout sin reintentar.
- Persistencia del presupuesto al abrir una nueva sesión independiente de DB. El SDK simulado comprueba que la reserva está confirmada antes de recibir una llamada.
- SDK simulado con salida estructurada: gasto registrado, detalles de caché/razonamiento, respuesta inválida rechazada sin crear señales y presupuesto bloqueado impidiendo llegar al SDK.
- Indicadores con serie plana de resultado conocido; velas abiertas, huecos, duplicados, antigüedad, señales vencidas y HOLD/EXIT sin posición.
- Entradas/salidas parciales manuales, costos netos, rechazo de posiciones cortas, comisión/deslizamiento de simulación y alertas sin IA que no cierran posiciones manuales.
- Un error del análisis de velas no borra una alerta protectora ya observada. Exclusión del worker y bloqueo de datos anteriores ante desconexión.
- Aportes, retiros, transferencias, dividendos, cargos, splits y correcciones trazables. Transferencia de tenencias entre brokers conservando costo.
- Identidad de instrumentos por mercado/clase/moneda, ratios CEDEAR históricos sin reescribir cantidades y bonos por 100 nominales.
- Valuación incompleta, cambio con fuente/metodología/fecha y valuación manual total específica por cuenta, sin duplicarla entre brokers.
- Escenarios con pérdidas, reserva de liquidez, aporte superior al disponible rechazado y asignación sin porcentajes inferidos.
- Límite mensual según Buenos Aires, conservando timestamps UTC. Backtest sin usar velas posteriores para decisiones previas.
- Aislamiento demo/personal, token de modificación, duplicados CSV, exportación/reimportación y correcciones que no pueden dejar saldo corto.
- Telegram bloqueado sin autorización explícita, sin acceso de red en la prueba.
- Navegación completa, cambio claro/oscuro, espacios demo/personal y ausencia de desbordamiento horizontal en cada pantalla.
- Formularios reales de instrumento→compra→cotización→cartera; ejecución simulada y escenario→error validado, en escritorio y móvil.

## Qué NO se verificó

- **PostgreSQL y construcción/ejecución de contenedores:** Docker CLI existe, pero el motor de Docker Desktop no estaba iniciado. Se validó Compose y se entregaron Dockerfiles, dependencias fijadas y migraciones compatibles; no se afirma haber ejecutado la aplicación sobre PostgreSQL.
- **OpenAI real:** sin habilitación ni claves configuradas para esta aplicación. SDK y control de gasto probados con dobles locales; ningún consumo real. Antes de habilitar: verificar modelo compatible, tarifas oficiales y su fecha, configurar credenciales y contrastar consumo con proveedor.
- **Telegram real:** sin autorización ni credenciales; no se enviaron mensajes externos. El transporte está implementado y desactivado con dos interruptores.
- **Brokers/cotizaciones argentinas automáticas:** no conectados. Carga manual y CSV funcionales; integrar una fuente exige revisar disponibilidad, licencia y costo.
- **Rentabilidad o seguridad de una estrategia en mercado real:** no evaluadas. El backtest usa datos sintéticos, reglas fijas, costos y evaluación separada; no atribuye nada a IA ni habilita capital real.
- **Producción, exposición por red o ejecución real:** no realizadas. El modo local requiere autenticación real y HTTPS antes de exponerse.
- **Workflow remoto de CI:** archivo entregado; no se subió repositorio ni se ejecutó en GitHub.

Pytest emite una advertencia de deprecación de Starlette sobre su transporte TestClient/httpx. Las 24 pruebas pasan; no afecta el tráfico de la aplicación ni representa una verificación de un proveedor externo.

## Estado del presupuesto entregado

Consumo real estimado persistido: **USD 0**. Reservas en curso: **USD 0**. Presupuesto inicial: **USD 5** total; umbral de nuevas llamadas: **USD 4,50**. IA, Telegram y datos públicos automáticos quedan desactivados. No se contrataron servicios, no se publicaron sitios ni se ejecutaron operaciones financieras.

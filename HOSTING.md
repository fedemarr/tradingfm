# Despliegue privado en Vercel

Repositorio: https://github.com/fedemarr/tradingfm. Proyecto preparado en el equipo `fmcodes-projects` con nombre `tradingfm`.

**Despliegue publicado:** https://tradingfm-three.vercel.app. Next.js y FastAPI respondieron correctamente con autenticación. La base dedicada `tradingfm-db` está conectada a producción en el plan gratuito de Neon. El espacio personal está vacío y el consumo de IA es USD 0. El worker continuo no está activado en la nube.

Acceso privado: Vercel puede pedir iniciar sesión en la cuenta del equipo; después usar el usuario y contraseña de `.local/ACCESO-VERCEL.txt`. Las credenciales no se publicaron en GitHub.

## Arquitectura alojada

`vercel.json` declara dos servicios bajo el mismo dominio: Next.js en `/` y FastAPI en `/api/*`. Se conserva el funcionamiento local por proxy a `127.0.0.1:8000` cuando no se ejecuta en Vercel.

El backend alojado exige PostgreSQL persistente; rechaza arrancar sobre SQLite o sin credenciales estables. La migración de Alembic se ejecuta durante el build del servicio Python. Los eventos demo y personales permanecen separados; el contador de IA es único dentro de la base compartida. Para todo cliente con IA habilitada debe usarse esa misma base canónica: no habilitar una segunda instancia paga sobre un SQLite independiente ni restaurar un presupuesto anterior sin conciliación.

El proyecto mantiene la protección de Vercel de la cuenta. Además, interfaz y API requieren HTTP Basic mediante TLS. Las credenciales se generan de forma aleatoria y se guardan solo en `.local/hosted-credentials.json`, excluido de Git y de los archivos enviados al despliegue. No hay contraseña pública predeterminada. `API_TOKEN` permanece estable entre instancias y sigue protegiendo modificaciones junto con la validación de origen.

## Variables alojadas

- `HOSTED_MODE=true`.
- `DATABASE_URL`: PostgreSQL dedicado, con TLS. Las URL `postgres://` y `postgresql://` de Neon se adaptan al driver psycopg.
- `PULSE_AUTH_USERNAME` y `PULSE_AUTH_PASSWORD`: credenciales privadas de acceso. Contraseña mínima de 20 caracteres, generada con 32 bytes aleatorios.
- `API_TOKEN`: secreto estable de al menos 32 caracteres.
- `PULSE_ALLOWED_HOSTS`: dominios adicionales autorizados. Los dominios específicos inyectados en `VERCEL_URL` y `VERCEL_PROJECT_PRODUCTION_URL` también se reconocen.
- `AI_ENABLED=false`, `PUBLIC_MARKET_ENABLED=false`, `TELEGRAM_ENABLED=false`, `TELEGRAM_EXTERNAL_AUTHORIZED=false` al preparar el entorno. No se gastan tokens ni se envían mensajes.

`scripts/configure_hosted.py` configura estos valores mediante stdin sin imprimir los secretos. Requiere la CLI autenticada y el proyecto vinculado. No crea bases ni habilita facturación. No subir `.env`, `.env.local`, `.local/`, backups, bases locales o credenciales a GitHub.

## Base de datos y worker

La cuenta tiene una integración Neon existente. Sus recursos de otras aplicaciones no se reutilizan. Para este proyecto se creó la base dedicada `tradingfm-db` en el plan `free_v3`, confirmado como gratuito por la CLI, al completar el despliegue solicitado. No se activaron Launch/Scale ni mejoras pagas.

El worker continuo está implementado en `backend/app/worker.py` y tiene imagen `backend/worker.Dockerfile`. No está habilitado automáticamente por el archivo actual de Vercel. Activarlo requiere configurar un proceso persistente contra la misma base; el frontend por sí solo no monitorea stops cuando está cerrado. La API muestra el heartbeat real, sin simular un worker activo.

No sustituir el worker de 30 segundos por un cron diario ni afirmar protección continua sin comprobar su ejecución. Vercel Daemons puede alojarlo en un despliegue separado/configuración adicional; tiene consumo de infraestructura independiente del presupuesto de USD 5 de IA. Un worker que consulta PostgreSQL constantemente puede impedir el autosuspend de una base gratuita y consumir su cuota, aun con IA desactivada.

## Comandos

```powershell
vercel.cmd link --yes --project tradingfm --scope fmcodes-projects
.venv/Scripts/python.exe scripts/configure_hosted.py
# Después de autorizar y conectar una base dedicada:
vercel.cmd deploy --prod --scope fmcodes-projects
```

Los despliegues automáticos se limitan a `main`. Las otras ramas no se despliegan automáticamente: no se conectan previews a la base personal de producción. Los comentarios automáticos de Vercel están desactivados. Antes de habilitar previews, usar una base y presupuesto de pruebas separados, sin IA paga.

## Verificaciones de seguridad agregadas

- 26 pruebas backend: se agregaron acceso autenticado a lecturas y modificaciones, rechazo de hosts/orígenes extraños y bloqueo cuando falta configuración de acceso.
- `node frontend/tests/hosted-auth.mjs` ejecutado desde `frontend` como `node tests/hosted-auth.mjs`: inicia Next en un puerto libre, confirma 401 para HTML/API sin credenciales, 200 con acceso correcto y 401 con contraseña incorrecta. No usa la contraseña real.
- Next build y TypeScript pasan con el proxy de autenticación.
- La inspección `vercel deploy --dry` excluye secretos, bases, backups y datos locales.

El despliegue remoto se verificó por HTTP autenticado: interfaz, health, demo y espacio personal. El script `scripts/verify_hosted.py URL --write-demo` verifica además escritura/lectura y anulación de un movimiento ficticio con auditoría, sin modificar el espacio personal ni consumir IA. No se afirma monitoreo continuo mientras el worker no tenga heartbeat.

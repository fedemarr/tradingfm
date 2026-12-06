"""Optional transport. No automatic retries on ambiguous deliveries.
Disabled by default and gated separately on explicit external-message authorization.
"""

import httpx

from .config import settings


class TelegramAdapter:
    def send(self, message):
        if not (settings.telegram_enabled and settings.telegram_external_authorized):
            raise ValueError("Telegram desactivado o sin autorización explícita para mensajes externos")
        if not settings.telegram_bot_token or not settings.telegram_chat_id:
            raise ValueError("Faltan credenciales de Telegram en backend")
        with httpx.Client(timeout=10) as client:
            response = client.post(
                f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage",
                json={"chat_id": settings.telegram_chat_id, "text": message[:3500]},
            )
            response.raise_for_status()
            result = response.json()
            if not result.get("ok"):
                raise ValueError("Telegram rechazó la entrega")
            return result["result"]["message_id"]


def deliver_pending(workspace):
    from .db import Session, add_record, records

    if not (settings.telegram_enabled and settings.telegram_external_authorized):
        return
    with Session() as session:
        attempted = {r.key for r in records(session, workspace, "delivery")}
        pending = records(session, workspace, "notification")[-20:]
    for notification in pending:
        if notification.id in attempted:
            continue
        # Persist attempt BEFORE external side effect; a crash may lose a message,
        # but never silently replays a potentially delivered financial alert.
        with Session.begin() as session:
            add_record(session, workspace, "delivery", {"status": "attempted", "notification": notification.id}, notification.id)
        try:
            prefix = "DEMO · " if workspace == "demo" else "Pulse · "
            message_id = TelegramAdapter().send(prefix + notification.payload["message"] + "\n" + notification.created_at)
            outcome = {"notification": notification.id, "status": "delivered", "external_id": str(message_id)}
        except Exception as exc:
            outcome = {"notification": notification.id, "status": "uncertain", "error_type": type(exc).__name__}
        with Session.begin() as session:
            add_record(session, workspace, "delivery_result", outcome)

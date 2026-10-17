"""Alert notification channels."""
from __future__ import annotations


def send_terminal(message: str) -> None:
    print(f"🔔 {message}")


def send_telegram(message: str, token: str = "", chat_id: str = "", session=None) -> bool:
    """Send a Telegram message.

    Parameters
    ----------
    session:
        An ``AuditedSession`` or ``requests.Session`` to use for the HTTP
        call.  If *None*, falls back to ``requests.post`` directly (no audit).
    """
    if not token or not chat_id:
        return False

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        if session is not None:
            session.post(url, json={"chat_id": chat_id, "text": message}, timeout=10)
        else:
            import requests
            requests.post(url, json={"chat_id": chat_id, "text": message}, timeout=10)
        return True
    except Exception:  # noqa: BLE001
        return False


def dispatch(channel: str, message: str, **kwargs) -> None:
    if channel == "terminal":
        send_terminal(message)
    elif channel == "telegram":
        send_telegram(
            message,
            kwargs.get("token", ""),
            kwargs.get("chat_id", ""),
            session=kwargs.get("session"),
        )

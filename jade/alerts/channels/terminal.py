"""Alert notification channels."""
from __future__ import annotations

from ...logging_setup import get_logger

log = get_logger("jade.alerts.telegram")


def send_terminal(message: str) -> None:
    print(f"[alert] {message}")


def redact_token(text: str, token: str = "") -> str:
    """Remove a Telegram bot token from text before it is shown or logged."""
    return text.replace(token, "[REDACTED]") if token else text


def safe_error_message(error: BaseException, token: str = "") -> str:
    """Return an error string guaranteed not to contain the bot token."""
    return redact_token(str(error), token)


def send_telegram(message: str, token: str = "", chat_id: str = "", session=None) -> bool:
    """Send a Telegram message.

    Parameters
    ----------
    session:
        An ``AuditedSession`` or ``SecureSession`` to use for the HTTP call.
        If *None*, falls back to ``requests.post`` directly (no audit).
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
    except Exception as exc:  # noqa: BLE001
        # requests embeds the full URL, including the bot token, in exception
        # text. Log only the exception type so the credential cannot leak.
        log.warning("telegram.send_failed", error_type=type(exc).__name__)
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

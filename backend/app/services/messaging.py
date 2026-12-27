"""Channel-agnostic MessagingProvider interface for QuickStock AI Copilot.

Primary active channel: WebChat (in-app drawer + full-screen + voice orb).
Optional channels (WhatsApp via Twilio sandbox, Telegram Bot API) stay OFF by
default behind environment flags so QuickStock works 100% with WebChat alone.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.config import settings


class MessagingProvider(ABC):
    channel: str

    @abstractmethod
    def is_enabled(self) -> bool: ...

    @abstractmethod
    def format_reply(self, copilot_payload: dict[str, Any]) -> dict[str, Any]: ...


class WebChatProvider(MessagingProvider):
    """Primary in-app channel supporting rich interactive cards, actions, and voice."""

    channel = "webchat"

    def is_enabled(self) -> bool:
        return True

    def format_reply(self, copilot_payload: dict[str, Any]) -> dict[str, Any]:
        return {"channel": self.channel, **copilot_payload}


class WhatsAppProvider(MessagingProvider):
    """Optional Twilio WhatsApp sandbox provider — OFF by default."""

    channel = "whatsapp"

    def is_enabled(self) -> bool:
        return bool(
            settings.enable_whatsapp_channel
            and settings.twilio_account_sid
            and settings.twilio_auth_token
            and settings.twilio_whatsapp_from
        )

    def format_reply(self, copilot_payload: dict[str, Any]) -> dict[str, Any]:
        if not self.is_enabled():
            raise RuntimeError("WhatsApp channel is disabled. Set ENABLE_WHATSAPP_CHANNEL=true and Twilio credentials.")
        based_on = ", ".join(copilot_payload.get("based_on", []))
        body = f"{copilot_payload.get('reply', '')}\n\nBased on: {based_on}"
        return {
            "channel": self.channel,
            "to_provider": "twilio_whatsapp_sandbox",
            "from": settings.twilio_whatsapp_from,
            "body": body[:1500],
        }


class TelegramProvider(MessagingProvider):
    """Optional Telegram Bot API provider — OFF by default."""

    channel = "telegram"

    def is_enabled(self) -> bool:
        return bool(settings.enable_telegram_channel and settings.telegram_bot_token)

    def format_reply(self, copilot_payload: dict[str, Any]) -> dict[str, Any]:
        if not self.is_enabled():
            raise RuntimeError("Telegram channel is disabled. Set ENABLE_TELEGRAM_CHANNEL=true and TELEGRAM_BOT_TOKEN.")
        based_on = ", ".join(copilot_payload.get("based_on", []))
        return {
            "channel": self.channel,
            "to_provider": "telegram_bot_api",
            "text": f"{copilot_payload.get('reply', '')}\n\n_Based on: {based_on}_",
            "parse_mode": "Markdown",
        }


def get_channel_status() -> list[dict[str, Any]]:
    providers: list[MessagingProvider] = [
        WebChatProvider(),
        WhatsAppProvider(),
        TelegramProvider(),
    ]
    return [
        {
            "channel": p.channel,
            "enabled": p.is_enabled(),
            "primary": p.channel == "webchat",
        }
        for p in providers
    ]

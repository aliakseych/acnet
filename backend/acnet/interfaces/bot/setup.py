"""Best-effort Telegram bot configuration at startup: webhook, menu button, profile and commands.

Every call is idempotent (Telegram overwrites), so this runs on each start. A failing step is
logged and skipped so one Telegram error does not block the rest.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable
from pathlib import Path
from typing import TYPE_CHECKING

from aiogram.exceptions import TelegramAPIError
from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo

from acnet.infrastructure.i18n import JsonTranslator

if TYPE_CHECKING:
    from aiogram import Bot

    from acnet.config import BotConfig, Settings

log = logging.getLogger(__name__)

LOCALES_DIR = Path(__file__).resolve().parents[2] / "locales"
WEBHOOK_PATH = "/api/v1/telegram/webhook"
PUBLIC_COMMANDS = ("start", "help", "lang", "privacy", "terms")
# Karakalpak has no ISO 639-1 code Telegram accepts for per-language profiles; it gets the default profile.
NO_TELEGRAM_PROFILE = frozenset({"kaa"})


async def _attempt(label: str, call: Awaitable[object]) -> None:
    try:
        await call
    except TelegramAPIError as exc:
        log.warning("bot setup step %s failed: %s", label, exc)


async def configure_bot(bot: Bot, config: BotConfig, settings: Settings) -> None:
    translator = JsonTranslator(LOCALES_DIR, default_language=config.default_language)
    default = config.default_language

    await _attempt(
        "webhook",
        bot.set_webhook(
            url=settings.public_api_url.rstrip("/") + WEBHOOK_PATH,
            secret_token=settings.webhook_secret or None,
            drop_pending_updates=False,
        ),
    )
    await _attempt(
        "menu_button",
        bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(
                text=translator(default, "btn.open_app"),
                web_app=WebAppInfo(url=config.brand.app_url),
            )
        ),
    )

    targets: list[tuple[str | None, str]] = [(None, default)]
    targets += [(lang, lang) for lang in config.languages if lang not in NO_TELEGRAM_PROFILE]
    for code, text_lang in targets:
        commands = [
            BotCommand(command=name, description=translator(text_lang, f"cmd.{name}")) for name in PUBLIC_COMMANDS
        ]
        await _attempt(
            f"name[{code}]",
            bot.set_my_name(name=config.bot["name"][text_lang], language_code=code),
        )
        await _attempt(
            f"description[{code}]",
            bot.set_my_description(description=config.bot["description"][text_lang], language_code=code),
        )
        await _attempt(
            f"short_description[{code}]",
            bot.set_my_short_description(
                short_description=config.bot["short_description"][text_lang], language_code=code
            ),
        )
        await _attempt(f"commands[{code}]", bot.set_my_commands(commands=commands, language_code=code))

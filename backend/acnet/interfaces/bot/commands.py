"""Public bot commands: /start, /help, /lang, /privacy, /terms."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from acnet.domain.errors import NotFound

if TYPE_CHECKING:
    from acnet.container import Container

LANG_CALLBACK_PREFIX = "lang:set:"
LANGUAGE_BUTTONS_PER_ROW = 2


def start_keyboard_url(container: Container) -> str:
    return container.config.brand.app_url


def legal_url(container: Container, page: str, locale: str) -> str:
    return f"{container.config.brand.site_url.rstrip('/')}/{locale}/{page}"


def supported_language(container: Container, language_code: str | None) -> str:
    if language_code:
        short = language_code.split("-")[0].lower()
        if short in container.config.languages:
            return short
    return container.config.default_language


async def locale_for(container: Container, telegram_id: int, language_code: str | None) -> str:
    user = await container.store.users.get_by_telegram_id(telegram_id)
    if user is not None:
        return user.locale
    return supported_language(container, language_code)


def _brand(container: Container) -> dict[str, str]:
    return {"brand": container.config.brand.name}


def build_commands_router(container: Container) -> Router:
    router = Router(name="commands")
    t = container.translator

    async def locale_of(message: Message) -> str:
        assert message.from_user is not None
        return await locale_for(container, message.from_user.id, message.from_user.language_code)

    @router.message(CommandStart())
    async def on_start(message: Message) -> None:
        locale = await locale_of(message)
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=t(locale, "btn.open_app"), web_app=WebAppInfo(url=start_keyboard_url(container)))]
            ]
        )
        await message.answer(t(locale, "start.greeting", **_brand(container)), reply_markup=keyboard)

    @router.message(Command("help"))
    async def on_help(message: Message) -> None:
        locale = await locale_of(message)
        await message.answer(t(locale, "help.text", **_brand(container)))

    @router.message(Command("lang"))
    async def on_lang(message: Message) -> None:
        locale = await locale_of(message)
        languages = [code for code in container.config.languages]
        rows = [
            [
                InlineKeyboardButton(text=t(locale, f"lang.name.{code}"), callback_data=f"{LANG_CALLBACK_PREFIX}{code}")
                for code in languages[i : i + LANGUAGE_BUTTONS_PER_ROW]
            ]
            for i in range(0, len(languages), LANGUAGE_BUTTONS_PER_ROW)
        ]
        await message.answer(t(locale, "lang.choose"), reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

    @router.callback_query(lambda c: bool(c.data) and c.data.startswith(LANG_CALLBACK_PREFIX))
    async def on_lang_chosen(callback: CallbackQuery) -> None:
        assert callback.data is not None
        code = callback.data[len(LANG_CALLBACK_PREFIX) :]
        if code not in container.config.languages:
            await callback.answer()
            return
        try:
            await container.update_profile(callback.from_user.id, locale=code)
        except NotFound:
            text = t(await locale_for(container, callback.from_user.id, None), "lang.not_registered")
        else:
            text = t(code, "lang.changed", language=t(code, f"lang.name.{code}"))
        if isinstance(callback.message, Message):
            await callback.message.edit_text(text)
        await callback.answer()

    @router.message(Command("privacy"))
    async def on_privacy(message: Message) -> None:
        await _legal(message, "privacy", "privacy.text", "privacy.button")

    @router.message(Command("terms"))
    async def on_terms(message: Message) -> None:
        await _legal(message, "terms", "terms.text", "terms.button")

    async def _legal(message: Message, page: str, text_key: str, button_key: str) -> None:
        locale = await locale_of(message)
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text=t(locale, button_key), url=legal_url(container, page, locale))]]
        )
        await message.answer(t(locale, text_key, **_brand(container)), reply_markup=keyboard)

    return router

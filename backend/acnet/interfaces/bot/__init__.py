"""Telegram bot interface: aiogram dispatcher built from the application container."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from acnet.interfaces.bot.admin import build_admin_router
from acnet.interfaces.bot.commands import build_commands_router

if TYPE_CHECKING:
    from acnet.container import Container


def build_dispatcher(container: Container) -> Dispatcher:
    dispatcher = Dispatcher(storage=MemoryStorage())
    dispatcher.include_router(build_commands_router(container))
    dispatcher.include_router(build_admin_router(container))
    return dispatcher


__all__ = ["build_dispatcher"]

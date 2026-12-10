"""Telegram implementation of the Notifier port (aiogram Bot)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from typing import Any

from aiogram import Bot
from aiogram.types import BufferedInputFile, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.types.input_file import InputFile

from acnet.application.ports import Button, RelayedFile, UploadedFile


class _StreamingUpload(InputFile):
    """Feeds an UploadedFile's chunks straight into multipart sendDocument without buffering."""

    def __init__(self, file: UploadedFile) -> None:
        super().__init__(filename=file.name)
        self._file = file
        self.bytes_streamed = 0

    async def read(self, bot: Bot) -> AsyncIterator[bytes]:
        async for chunk in self._file.chunks:
            self.bytes_streamed += len(chunk)
            yield chunk


def _markup(buttons: Sequence[Sequence[Button]]) -> InlineKeyboardMarkup | None:
    if not buttons:
        return None
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=b.text, callback_data=b.callback_data, url=b.url) for b in row]
            for row in buttons
        ]
    )


class TelegramNotifier:
    def __init__(self, bot: Bot) -> None:
        self._bot = bot

    async def send(self, chat_id: int, text: str, buttons: Sequence[Sequence[Button]] = ()) -> None:
        await self._bot.send_message(
            chat_id,
            text,
            reply_markup=_markup(buttons),
            link_preview_is_disabled=True,
        )

    async def relay_file(self, chat_id: int, file: UploadedFile, caption: str | None = None) -> RelayedFile:
        upload = _StreamingUpload(file)
        message = await self._bot.send_document(chat_id, upload, caption=caption)
        document: Any = message.document
        if document is None:
            raise RuntimeError("sendDocument returned no document")
        return RelayedFile(name=file.name, size=upload.bytes_streamed, file_id=document.file_id)

    async def send_document_bytes(
        self, chat_id: int, name: str, data: bytes, caption: str | None = None
    ) -> None:
        await self._bot.send_document(chat_id, BufferedInputFile(data, filename=name), caption=caption)

    async def send_document_by_id(self, chat_id: int, file_id: str, caption: str | None = None) -> None:
        await self._bot.send_document(chat_id, file_id, caption=caption)

    async def file_url(self, file_id: str) -> str:
        telegram_file = await self._bot.get_file(file_id)
        if telegram_file.file_path is None:
            raise RuntimeError("getFile returned no file_path")
        return self._bot.session.api.file_url(self._bot.token, telegram_file.file_path)

"""Streams an outbound multipart/form-data body into the use case without spooling it to disk.

Text fields must precede the file parts. Each file part becomes an `UploadedFile` whose chunks are
handed over with backpressure: the request reader waits while the relay is behind.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import AsyncIterator, Callable
from pathlib import PurePosixPath
from typing import Any

from python_multipart.exceptions import MultipartParseError
from python_multipart.multipart import MultipartParser, parse_options_header

from acnet.application.context import Limits
from acnet.application.ports import UploadedFile
from acnet.domain.errors import ValidationFailed

PIECE_BYTES = 64 * 1024
HIGH_WATER_BYTES = 256 * 1024
MAX_FIELD_BYTES = 1_000_000
REQUIRED_FIELDS = ("mailbox_id", "to", "subject")
FILE_FIELD = b"files"


class _FilePipe:
    """Producer pushes chunks synchronously; the consumer pulls them asynchronously."""

    def __init__(self) -> None:
        self._chunks: deque[bytes] = deque()
        self._buffered = 0
        self._has_data = asyncio.Event()
        self._has_room = asyncio.Event()
        self._has_room.set()
        self._closed = False
        self._dropped = False
        self._error: BaseException | None = None

    def push(self, data: bytes) -> None:
        if self._dropped:
            return
        self._chunks.append(data)
        self._buffered += len(data)
        self._has_data.set()
        if self._buffered >= HIGH_WATER_BYTES:
            self._has_room.clear()

    def close(self) -> None:
        self._closed = True
        self._has_data.set()

    def fail(self, exc: BaseException) -> None:
        """Makes the consumer raise `exc` instead of reading further."""
        self._error = exc
        self._has_data.set()
        self._has_room.set()

    def drop(self) -> None:
        """Discards further data and unblocks the producer; used when the consumer stops reading."""
        self._dropped = True
        self._chunks.clear()
        self._buffered = 0
        self._has_room.set()
        self._has_data.set()

    async def wait_room(self) -> None:
        await self._has_room.wait()

    async def chunks(self) -> AsyncIterator[bytes]:
        while True:
            if self._error is not None:
                raise self._error
            if self._chunks:
                chunk = self._chunks.popleft()
                self._buffered -= len(chunk)
                if self._buffered < HIGH_WATER_BYTES:
                    self._has_room.set()
                yield chunk
                continue
            if self._closed or self._dropped:
                return
            self._has_data.clear()
            await self._has_data.wait()


class OutboundUpload:
    """Feeds request body pieces into the multipart parser and exposes fields and streamed files.

    `on_ready` fires once, when the first file part starts, so the consumer can run while the
    body is still being fed; otherwise a large chunk would wait on backpressure forever.
    """

    def __init__(self, boundary: bytes, limits: Limits, on_ready: Callable[[], None]) -> None:
        self._limits = limits
        self._on_ready = on_ready
        self.fields: dict[str, str] = {}
        self._files: asyncio.Queue[UploadedFile | BaseException | None] = asyncio.Queue()
        self._pipe: _FilePipe | None = None
        self._pipes: list[_FilePipe] = []
        self._aborted = False
        self._file_count = 0
        self._file_bytes = 0
        self._headers: dict[bytes, bytes] = {}
        self._header_name = bytearray()
        self._header_value = bytearray()
        self._part_name: str | None = None
        self._part_buf = bytearray()
        self._parser = MultipartParser(
            boundary,
            callbacks={
                "on_part_begin": self._on_part_begin,
                "on_header_begin": self._on_header_begin,
                "on_header_field": self._on_header_field,
                "on_header_value": self._on_header_value,
                "on_header_end": self._on_header_end,
                "on_headers_finished": self._on_headers_finished,
                "on_part_data": self._on_part_data,
                "on_part_end": self._on_part_end,
            },
        )

    async def feed(self, chunk: bytes) -> None:
        """Writes the body in small pieces so each file chunk stays bounded and backpressure applies."""
        for start in range(0, len(chunk), PIECE_BYTES):
            try:
                self._parser.write(chunk[start : start + PIECE_BYTES])
            except MultipartParseError as exc:
                raise ValidationFailed("malformed multipart body", code="invalid_multipart") from exc
            if self._pipe is not None:
                await self._pipe.wait_room()

    def finish(self) -> None:
        try:
            self._parser.finalize()
        except MultipartParseError as exc:
            raise ValidationFailed("malformed multipart body", code="invalid_multipart") from exc
        if self._pipe is not None:
            self._pipe.close()
        self._files.put_nowait(None)

    def fail(self, exc: BaseException) -> None:
        """Propagates a request-side failure into the use case, which then reports the abort."""
        self._aborted = True
        for pipe in self._pipes:
            pipe.fail(exc)
        self._files.put_nowait(exc)

    def abort(self) -> None:
        """Called when the use case stops consuming; the rest of the body is read and dropped."""
        self._aborted = True
        for pipe in self._pipes:
            pipe.drop()

    @property
    def aborted(self) -> bool:
        return self._aborted

    def submit_kwargs(self) -> dict[str, Any]:
        missing = [name for name in REQUIRED_FIELDS if name not in self.fields]
        if missing:
            raise ValidationFailed("fields must precede files", code="invalid_multipart")
        return {
            "mailbox_id": self.fields["mailbox_id"],
            "to": self.fields["to"],
            "subject": self.fields["subject"],
            "body": self.fields.get("body", ""),
            "files": self._file_stream(),
        }

    async def _file_stream(self) -> AsyncIterator[UploadedFile]:
        while (upload := await self._files.get()) is not None:
            if isinstance(upload, BaseException):
                raise upload
            yield upload

    def _on_part_begin(self) -> None:
        self._headers = {}
        self._part_name = None
        self._pipe = None
        self._part_buf.clear()

    def _on_header_begin(self) -> None:
        self._header_name.clear()
        self._header_value.clear()

    def _on_header_field(self, data: bytes, start: int, end: int) -> None:
        self._header_name += data[start:end]

    def _on_header_value(self, data: bytes, start: int, end: int) -> None:
        self._header_value += data[start:end]

    def _on_header_end(self) -> None:
        self._headers[bytes(self._header_name).lower()] = bytes(self._header_value)

    def _on_headers_finished(self) -> None:
        _, params = parse_options_header(self._headers.get(b"content-disposition"))
        name = params.get(b"name")
        if name is None:
            raise ValidationFailed("multipart part without a name", code="invalid_multipart")
        filename = params.get(b"filename")
        if filename is None:
            self._part_name = name.decode("utf-8", errors="replace")
            return
        if name != FILE_FIELD:
            raise ValidationFailed("unexpected file field", code="invalid_multipart")
        if any(field not in self.fields for field in REQUIRED_FIELDS):
            raise ValidationFailed("fields must precede files", code="invalid_multipart")
        self._file_count += 1
        if self._file_count > self._limits.outbound_max_files:
            raise ValidationFailed("too many files", code="too_many_files")
        pipe = _FilePipe()
        if self._aborted:
            pipe.drop()
        self._pipe = pipe
        self._pipes.append(pipe)
        name_text = PurePosixPath(filename.decode("utf-8", errors="replace")).name or "file"
        self._files.put_nowait(UploadedFile(name=name_text, size=0, chunks=pipe.chunks()))
        if self._file_count == 1:
            self._on_ready()

    def _on_part_data(self, data: bytes, start: int, end: int) -> None:
        size = end - start
        if self._pipe is not None:
            self._file_bytes += size
            if self._file_bytes > self._limits.outbound_max_bytes:
                raise ValidationFailed("attachments too large", code="file_too_large")
            self._pipe.push(bytes(data[start:end]))
            return
        if len(self._part_buf) + size > MAX_FIELD_BYTES:
            raise ValidationFailed("field too large", code="invalid_multipart")
        self._part_buf += data[start:end]

    def _on_part_end(self) -> None:
        if self._pipe is not None:
            self._pipe.close()
            self._pipe = None
            return
        if self._part_name is None:
            return
        try:
            self.fields[self._part_name] = bytes(self._part_buf).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValidationFailed("fields must be UTF-8", code="invalid_multipart") from exc

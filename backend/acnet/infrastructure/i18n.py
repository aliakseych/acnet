"""JSON-backed translator: one `<lang>.json` per locale, flat dotted keys."""

from __future__ import annotations

import json
from pathlib import Path


class _KeepPlaceholder(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


class JsonTranslator:
    def __init__(self, locales_dir: Path | str, *, default_language: str = "uz") -> None:
        self._default = default_language
        self._tables: dict[str, dict[str, str]] = {
            path.stem: json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(Path(locales_dir).glob("*.json"))
        }

    def __call__(self, locale: str, key: str, /, **params: object) -> str:
        for language in (locale, self._default):
            table = self._tables.get(language)
            if table is not None and key in table:
                return table[key].format_map(_KeepPlaceholder(params))
        return key

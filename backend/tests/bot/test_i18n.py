from __future__ import annotations

import json
import re
from pathlib import Path

from acnet.infrastructure.i18n import JsonTranslator

ROOT = Path(__file__).resolve().parents[2]
LOCALES = ROOT / "acnet" / "locales"
NOTIFICATION_KEYS_MD = ROOT / "acnet" / "application" / "NOTIFICATION_KEYS.md"
LANGS = ["uz", "ru", "en", "kaa", "tg", "kk", "ky"]
PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")


def _table(lang: str) -> dict[str, str]:
    return json.loads((LOCALES / f"{lang}.json").read_text(encoding="utf-8"))


def _notification_keys() -> set[str]:
    text = NOTIFICATION_KEYS_MD.read_text(encoding="utf-8")
    return set(re.findall(r"`((?:admin|user|transfer|btn)\.[a-z_]+)`", text))


def test_all_languages_have_identical_key_sets():
    base = set(_table("uz"))
    for lang in LANGS:
        assert set(_table(lang)) == base, lang


def test_every_notification_key_is_translated_in_every_language():
    keys = _notification_keys()
    assert len(keys) >= 24
    for lang in LANGS:
        missing = keys - set(_table(lang))
        assert not missing, (lang, missing)


def test_placeholders_match_across_languages():
    base = _table("uz")
    for key, template in base.items():
        expected = set(PLACEHOLDER.findall(template))
        for lang in LANGS:
            assert set(PLACEHOLDER.findall(_table(lang)[key])) == expected, (lang, key)


def test_translate_formats_params_in_requested_locale(translator):
    assert translator("ru", "user.mailbox_active", address="a@b.test") != translator(
        "en", "user.mailbox_active", address="a@b.test"
    )
    assert "a@b.test" in translator("en", "user.mailbox_active", address="a@b.test")


def test_falls_back_to_default_language_then_key(translator):
    assert translator("zz", "user.mailbox_active", address="x@y") == translator(
        "uz", "user.mailbox_active", address="x@y"
    )
    assert translator("en", "no.such.key") == "no.such.key"


def test_missing_param_leaves_placeholder_instead_of_crashing(translator):
    text = translator("en", "user.mailbox_active")
    assert "{address}" in text


def test_params_containing_braces_are_inserted_verbatim(translator):
    assert "{x}" in translator("en", "user.mailbox_active", address="{x}")


def test_directory_loader_reads_all_seven_locales(tmp_path):
    for lang in LANGS:
        (tmp_path / f"{lang}.json").write_text(json.dumps({"k": lang}), encoding="utf-8")
    translator = JsonTranslator(tmp_path, default_language="uz")
    assert translator("tg", "k") == "tg"

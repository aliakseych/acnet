"""Generate a DKIM RSA key pair and print the DNS TXT record to publish.

Usage (from backend/):
    uv run python -m acnet.infrastructure.mail.dkim_keygen --out ../secrets/dkim.pem

Uses the system `openssl` so no extra Python dependency is needed. Refuses to overwrite an existing key.
Set DKIM_PRIVATE_KEY_PATH to the generated file and DKIM_SELECTOR to the selector printed here.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
from pathlib import Path

DEFAULT_CONFIG = "../config/botconfig.json"


def generate(out: Path, bits: int) -> bytes:
    if out.exists():
        raise SystemExit(f"refusing to overwrite existing key: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["openssl", "genrsa", "-out", str(out), str(bits)],
        check=True,
        capture_output=True,
    )
    os.chmod(out, 0o600)
    return out.read_bytes()


def public_key_der_b64(private_pem: bytes) -> str:
    der = subprocess.run(
        ["openssl", "rsa", "-pubout", "-outform", "DER"],
        input=private_pem,
        check=True,
        capture_output=True,
    ).stdout
    return base64.b64encode(der).decode("ascii")


def txt_record(selector: str, domain: str, private_pem: bytes) -> tuple[str, str]:
    name = f"{selector}._domainkey.{domain}"
    value = f"v=DKIM1; k=rsa; p={public_key_der_b64(private_pem)}"
    return name, value


def _default_domain(config_path: str) -> str:
    with open(config_path, encoding="utf-8") as fh:
        return json.load(fh)["brand"]["root_domain"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True, help="where to write the private key (PEM)")
    parser.add_argument("--selector", default=os.environ.get("DKIM_SELECTOR", "acnet"))
    parser.add_argument("--domain", help="signing domain; defaults to brand.root_domain from the config")
    parser.add_argument("--config", default=os.environ.get("CONFIG_PATH", DEFAULT_CONFIG))
    parser.add_argument("--bits", type=int, default=2048)
    args = parser.parse_args(argv)

    domain = args.domain or _default_domain(args.config)
    private_pem = generate(args.out, args.bits)
    name, value = txt_record(args.selector, domain, private_pem)
    print(f"Key written to {args.out} (chmod 600). Publish this DNS TXT record:")
    print(f"  {name}  TXT  \"{value}\"")
    return 0


if __name__ == "__main__":
    sys.exit(main())

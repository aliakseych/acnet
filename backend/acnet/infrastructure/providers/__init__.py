"""Identity provider adapters (EMIS, Kundalik/eMaktab, HEMIS). See README.md."""

from acnet.infrastructure.providers.registry import ProviderSettings, build_providers

__all__ = ["ProviderSettings", "build_providers"]

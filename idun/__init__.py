"""Idun SDK public API."""
import os

from . import keyring_store, providers, retro, verification
from .auth import load_token, login, maybe_refresh
from .client import (
    Conversation,
    IdunClient,
    IdunResult,
    Step,
    _normalize_output,
    diff_traces,
    format_diff,
)
from .prompts import get_prompt, list_packs, load_pack, run_pack
from .providers import (
    Completion,
    Provider,
    complete,
    cost_table,
    estimate_cost,
    get_provider,
    list_providers,
    support_matrix,
    support_matrix_text,
)

__all__ = [
    "Completion",
    "Conversation",
    "IdunClient",
    "IdunResult",
    "Provider",
    "Step",
    "_normalize_output",
    "complete",
    "cost_table",
    "diff_traces",
    "estimate_cost",
    "format_diff",
    "get_prompt",
    "get_provider",
    "keyring_store",
    "list_packs",
    "list_providers",
    "load_pack",
    "load_token",
    "login",
    "logo_path",
    "maybe_refresh",
    "openapi_path",
    "providers",
    "retro",
    "run_pack",
    "support_matrix",
    "support_matrix_text",
    "verification",
]
__version__ = "1.0.35"


def logo_path(variant: str = "white") -> str:
    """Path to the bundled Microsoft Foundry logo asset.

    variant: 'white' (Stroke/White, for dark UIs) or 'color' (Color).
    Resolves relative to this package so it works after `pip install`.
    """
    name = "foundry_logo_white.svg" if variant == "white" else "foundry_logo_color.svg"
    return os.path.join(os.path.dirname(__file__), "data", name)


def openapi_path() -> str:
    """Path to the bundled OpenAPI 3 spec describing the completion API.

    Resolves relative to this package so it works after `pip install`.
    """
    return os.path.join(os.path.dirname(__file__), "openapi.json")

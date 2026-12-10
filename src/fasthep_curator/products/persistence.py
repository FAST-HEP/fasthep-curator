"""Persistence callables for curator's JSON products (fasthep-flow ``persistence.md``).

Schema snapshots and schema comparisons are plain data (a dict, or a list of dicts when
partition products were merged). Flow's payload helper stores them as one JSON payload,
``product.json``, and refuses whatever JSON would change on the way (tuples, non-string
keys, non-finite numbers) or cannot store, naming the producer, output and kind.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from hepflow.model.persistence import (
    SaveOutcome,
    load_json_payload,
    save_json_payload,
)


def save_json_value(
    value: Any,
    *,
    root: Path,
    params: dict[str, Any],
    identity: dict[str, Any],
) -> SaveOutcome:
    """Write a schema product (dict or list of dicts) as ``product.json`` below ``root``."""
    del params
    subject = (
        f"{identity.get('product_kind', 'schema product')} "
        f"(producer {identity.get('producer_node')!r}, "
        f"output {identity.get('output_name')!r})"
    )
    if not isinstance(value, dict | list):
        raise ValueError(
            f"{subject}: a schema product is a dict or a list of dicts, not "
            f"{type(value).__name__}"
        )
    if isinstance(value, list) and not all(isinstance(item, dict) for item in value):
        raise ValueError(
            f"{subject}: a schema product that is a list must be a list of dicts"
        )
    return save_json_payload(value, root=root, identity=identity)


def load_json_value(
    root: Path,
    payloads: Sequence[Path],
    *,
    params: dict[str, Any],
    variant: str | None,
    locator: str | None,
) -> Any:
    """Read the value back from ``product.json``."""
    del root, params, variant, locator
    return load_json_payload(payloads)

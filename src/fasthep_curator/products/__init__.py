from __future__ import annotations

from pathlib import Path
from typing import Any

from hepflow.build_layout import BuildPaths
from hepflow.runtime.materialize import materialize_product
from hepflow.utils import write_json


def merge_schema_products(
    values: list[dict[str, Any]],
    *,
    node: Any,
    output_name: str,
    dataset_name: str | None = None,
) -> dict[str, Any] | list[dict[str, Any]]:
    del node, output_name, dataset_name
    if len(values) == 1:
        return values[0]
    return list(values)


def materialize_schema_product(
    value: dict[str, Any],
    *,
    node: Any,
    output_name: str,
    outdir: str | Path,
    build_paths: BuildPaths | None = None,
) -> dict[str, Any]:
    del output_name
    return _materialize_json_product(
        value,
        node=node,
        outdir=outdir,
        build_paths=build_paths,
        family="schemas",
    )


def materialize_schema_comparison_product(
    value: dict[str, Any],
    *,
    node: Any,
    output_name: str,
    outdir: str | Path,
    build_paths: BuildPaths | None = None,
) -> dict[str, Any]:
    del output_name
    return _materialize_json_product(
        value,
        node=node,
        outdir=outdir,
        build_paths=build_paths,
        family="comparisons",
    )


def _materialize_json_product(
    value: dict[str, Any],
    *,
    node: Any,
    outdir: str | Path,
    build_paths: BuildPaths | None,
    family: str,
) -> dict[str, Any]:
    item = materialize_product(
        node,
        outdir=outdir,
        build_paths=build_paths,
        family=family,
        suffix="json",
        write=lambda path: write_json(value, path),
    )
    return {"value": value, "items": [item]}


__all__ = [
    "materialize_schema_comparison_product",
    "materialize_schema_product",
    "merge_schema_products",
]

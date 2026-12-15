from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import awkward as ak
from hepflow.model.hooks import Hook, HookParams, default_node_output, on
from hepflow.model.io import OutputResult


def write_branches_report(
    target: Any,
    *,
    path: str | None = None,
    out: str | None = None,
    format: str = "json",
    ctx: dict[str, Any] | None = None,
) -> OutputResult:
    del ctx
    if format != "json":
        raise ValueError(f"Unsupported branches report format: {format!r}")

    array = _normalise_target(target)

    fields = list(array.fields)
    report = {
        "kind": "branches",
        "n_fields": len(fields),
        "fields": fields,
    }

    output_path = _resolve_output_path(path=path, out=out, format=format)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)

    return OutputResult(
        kind="report",
        path=str(output_path),
        metadata={
            "format": format,
            "fields": fields,
            "n_fields": len(fields),
        },
    )


def _normalise_target(target: Any) -> ak.Array:
    if isinstance(target, ak.Array):
        return target

    if isinstance(target, dict):
        return ak.Array(target)

    raise TypeError("branches hook expects an awkward.Array or dict[str, array-like]")


def _resolve_output_path(
    *,
    path: str | None,
    out: str | None,
    format: str,
) -> Path:
    if path:
        return Path(path)

    stem = out or "branches_report"
    return Path("reports") / f"{stem}.{format}"


class BranchesParams(HookParams):
    path: str | None = None
    out: str | None = None
    format: str = "json"


class Branches(Hook):
    """Observe: write the field names of each node it is bound to (``at:``)."""

    name = "hep.branches"
    scopes = ("node",)
    provides_artifacts = ("branches",)
    Params = BranchesParams

    def __init__(self, params: BranchesParams | None = None) -> None:
        super().__init__(params)
        self.reports: list[dict[str, Any]] = []

    @on("run.after_node")
    def after(self, *, node: Any, outputs: Any, **_: Any) -> None:
        result = write_branches_report(
            default_node_output(node, outputs),
            path=self.params.path,
            out=self.params.out,
            format=self.params.format,
        )
        self.reports.append({"node": str(node.id), "path": result.path})

    def results(self) -> dict[str, Any]:
        return {"reports": list(self.reports)}

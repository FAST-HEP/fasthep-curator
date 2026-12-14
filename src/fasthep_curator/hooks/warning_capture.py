from __future__ import annotations

import warnings
from contextlib import contextmanager
from typing import Any

import msgspec
from hepflow.model.hooks import Hook, on


class WarningCaptureParams(msgspec.Struct):
    always: bool = True


class WarningCaptureHook(Hook):
    """Augment: collects the warnings of every node into ``ctx["_warnings"]``."""

    name = "hep.warning_capture"
    mode = "augment"
    Params = WarningCaptureParams

    def __init__(self, params: WarningCaptureParams | None = None) -> None:
        super().__init__(params)
        self.always = True if params is None else params.always
        self.records: list[dict[str, Any]] = []

    @on("run.around_node")
    @contextmanager
    def around_node(self, *, node, inputs: dict[str, Any], ctx: dict[str, Any]):
        del inputs
        with warnings.catch_warnings(record=True) as caught:
            if self.always:
                warnings.simplefilter("always")
            yield

        partition = ctx.get("partition") or {}
        if not isinstance(partition, dict):
            partition = {}
        for item in caught:
            record = {
                "node_id": node.id,
                "role": node.role,
                "impl": node.impl,
                "category": item.category.__name__,
                "message": str(item.message),
                "filename": item.filename,
                "lineno": item.lineno,
                "partition_id": partition.get("id"),
                "dataset_name": ctx.get("dataset_name"),
            }
            if partition:
                record["partition"] = dict(partition)
            self.records.append(record)
            ctx.setdefault("_warnings", []).append(record)

    @on("run.end")
    def run_end(self, *, plan, ctx: dict[str, Any], summary: dict[str, Any]) -> None:
        del plan, ctx
        summary.setdefault("warnings", list(self.records))

    def summary(self) -> dict[str, Any]:
        return {"warnings": list(self.records)}

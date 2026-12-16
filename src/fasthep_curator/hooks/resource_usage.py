from __future__ import annotations

import resource
import time
from pathlib import Path
from typing import Any

from hepflow.model.hooks import Hook, on

_PROC_STATUS = Path("/proc/self/status")
_PROC_CLEAR_REFS = Path("/proc/self/clear_refs")


class ResourceUsageHook(Hook):
    """Record wall time, CPU time and peak memory of every partition.

    Bind ``run.before_node`` and ``run.after_node`` as well (profile
    ``resource_usage_nodes``) to also record every node of the partition: wall time,
    CPU time, the resident set size before and after the node and the peak reached
    while it ran. The peak of the partition is then the maximum over its nodes, since
    the kernel counter is reset at each node.

    ``max_rss_mb`` is the peak resident set size while the partition ran. It is
    per partition when the kernel lets the peak be reset (Linux
    ``/proc/self/clear_refs``); otherwise it is the peak of the whole process so
    far and ``max_rss_scope`` says ``process``. CPU times are deltas of
    ``getrusage(RUSAGE_SELF)`` and cover all threads of the process.
    """

    name = "hep.resource_usage"
    mode = "observe"

    def __init__(self, params: Any = None) -> None:
        super().__init__(params)
        self.records: list[dict[str, Any]] = []
        self._started: dict[str, dict[str, Any]] = {}
        self._node_started: dict[str, Any] = {}
        self._node_peak: dict[str, float] = {}
        self.node_records: list[dict[str, Any]] = []

    @on("run.partition_start")
    def partition_start(self, *, partition, ctx: dict[str, Any]) -> None:
        del ctx
        usage = resource.getrusage(resource.RUSAGE_SELF)
        self._started[_partition_id(partition)] = {
            "wall": time.perf_counter(),
            "user": usage.ru_utime,
            "sys": usage.ru_stime,
            "peak_reset": _reset_peak_rss(),
        }

    @on("run.partition_end")
    def partition_end(self, *, partition, ctx: dict[str, Any], value_store) -> None:
        del value_store
        partition_id = _partition_id(partition)
        start = self._started.pop(partition_id, None)
        if start is None:
            return
        usage = resource.getrusage(resource.RUSAGE_SELF)
        peak_mb = _peak_rss_mb() if start["peak_reset"] else None
        folded = self._node_peak.pop(partition_id, None)
        if folded is not None:
            peak_mb = max(folded, peak_mb or 0.0)
        scope = "partition"
        if peak_mb is None:
            peak_mb = usage.ru_maxrss / 1024.0  # kilobytes on Linux
            scope = "process"
        record: dict[str, Any] = {
            "partition_id": partition_id,
            "dataset_name": ctx.get("dataset_name"),
            "wall_time_s": round(time.perf_counter() - start["wall"], 3),
            "cpu_user_s": round(usage.ru_utime - start["user"], 3),
            "cpu_sys_s": round(usage.ru_stime - start["sys"], 3),
            "max_rss_mb": round(peak_mb, 1),
            "max_rss_scope": scope,
        }
        self.records.append(record)

    @on("run.before_node")
    def before_node(self, *, node, inputs: dict[str, Any], ctx: dict[str, Any]) -> None:
        del inputs
        partition_id = _ctx_partition_id(ctx)
        # Keep the peak so far, then reset the counter to see the peak of this node.
        before_peak = _peak_rss_mb()
        if before_peak is not None:
            folded = self._node_peak.get(partition_id, 0.0)
            self._node_peak[partition_id] = max(folded, before_peak)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        self._node_started[_node_key(partition_id, node)] = {
            "wall": time.perf_counter(),
            "cpu": usage.ru_utime + usage.ru_stime,
            "rss": _current_rss_mb(),
            "reset": _reset_peak_rss(),
        }

    @on("run.after_node")
    def after_node(
        self, *, node, inputs: dict[str, Any], outputs: Any, ctx: dict[str, Any]
    ) -> None:
        del inputs, outputs
        partition_id = _ctx_partition_id(ctx)
        start = self._node_started.pop(_node_key(partition_id, node), None)
        if start is None:
            return
        usage = resource.getrusage(resource.RUSAGE_SELF)
        peak = _peak_rss_mb() if start["reset"] else None
        if peak is not None:
            folded = self._node_peak.get(partition_id, 0.0)
            self._node_peak[partition_id] = max(folded, peak)
        self.node_records.append(
            {
                "partition_id": partition_id,
                "dataset_name": ctx.get("dataset_name"),
                "node_id": str(getattr(node, "id", "")),
                "impl": str(getattr(node, "impl", "")),
                "role": str(getattr(node, "role", "")),
                "wall_time_s": round(time.perf_counter() - start["wall"], 4),
                "cpu_s": round(usage.ru_utime + usage.ru_stime - start["cpu"], 4),
                "rss_start_mb": _round(start["rss"]),
                "rss_end_mb": _round(_current_rss_mb()),
                "peak_rss_mb": _round(peak),
            }
        )

    def results(self) -> dict[str, Any]:
        results: dict[str, Any] = {"resource_usage": list(self.records)}
        if self.node_records:
            results["resource_usage_nodes"] = list(self.node_records)
        return results


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 1)


def _ctx_partition_id(ctx: dict[str, Any]) -> str:
    return _partition_id(ctx.get("partition"))


def _node_key(partition_id: str, node: Any) -> str:
    return f"{partition_id}::{getattr(node, 'id', '')}"


def _current_rss_mb() -> float | None:
    try:
        with _PROC_STATUS.open() as handle:
            for line in handle:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / 1024.0
    except (OSError, ValueError, IndexError):
        pass
    return None


def _partition_id(partition: Any) -> str:
    if partition is None:
        return ""
    if isinstance(partition, dict):
        return str(partition.get("id") or "")
    return str(getattr(partition, "id", "") or "")


def _reset_peak_rss() -> bool:
    """Reset the kernel's peak RSS counter; False when not permitted."""
    try:
        with _PROC_CLEAR_REFS.open("w") as handle:
            handle.write("5")
    except OSError:
        return False
    return True


def _peak_rss_mb() -> float | None:
    try:
        with _PROC_STATUS.open() as handle:
            for line in handle:
                if line.startswith("VmHWM:"):
                    return int(line.split()[1]) / 1024.0
    except (OSError, ValueError, IndexError):
        pass
    return None

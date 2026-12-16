from __future__ import annotations

import json
import warnings
from types import SimpleNamespace

import awkward as ak
import pytest
from hepflow.compiler.hook_bindings import resolve_hook_bindings
from hepflow.compiler.stream_flow import context_symbols_from_plan
from hepflow.model.plan import ExecutionNode, ExecutionPartition, ExecutionPlan
from hepflow.runtime.hooks.manager import HookManager

from fasthep_curator.hooks.dataset_context import DatasetContextHook
from fasthep_curator.hooks.error_report import ErrorReportHook, ErrorReportParams
from fasthep_curator.hooks.resource_usage import ResourceUsageHook
from fasthep_curator.hooks.warning_capture import WarningCaptureHook

CURATOR_HOOK_REGISTRY = {
    "hooks": {
        "hep.dataset_context": {
            "impl": "fasthep_curator.hooks.dataset_context:DatasetContextHook",
        },
        "hep.error_report": {
            "impl": "fasthep_curator.hooks.error_report:ErrorReportHook",
        },
        "hep.resource_usage": {
            "impl": "fasthep_curator.hooks.resource_usage:ResourceUsageHook",
        },
        "hep.warning_capture": {
            "impl": "fasthep_curator.hooks.warning_capture:WarningCaptureHook",
        },
    }
}


def test_dataset_context_hook_populates_partition_context() -> None:
    partition = ExecutionPartition(
        id="events__dy__0",
        dataset="dy",
        file="dy.root",
        source="events",
        part="0",
        start=0,
        stop=10,
    )
    ctx = {
        "datasets": {
            "dy": {
                "name": "dy",
                "eventtype": "data",
                "group": "zjets",
                "meta": {"xs": 1.5},
            }
        }
    }

    DatasetContextHook().partition_start(partition=partition, ctx=ctx)

    assert ctx["partition"]["id"] == "events__dy__0"
    assert ctx["dataset_name"] == "dy"
    assert ctx["dataset_is_data"] is True
    assert ctx["dataset_group"] == "zjets"
    assert ctx["dataset_xs"] == 1.5
    assert ctx["dataset_k_factor"] == 1.0


def test_dataset_context_hook_declares_every_dataset_key_it_sets() -> None:
    # Flow reads provides_context to tell context names from branches in a plan.
    partition = ExecutionPartition(
        id="events__dy__0",
        dataset="dy",
        file="dy.root",
        source="events",
        part="0",
        start=0,
        stop=10,
    )
    ctx = {
        "datasets": {
            "dy": {
                "name": "dy",
                "eventtype": "mc",
                "meta": {
                    "xs": 1.5,
                    "k_factor": 1.1,
                    "n_unskimmed_events": 10,
                    "filter_efficiency": 0.5,
                },
            }
        }
    }

    before = set(ctx)

    DatasetContextHook().partition_start(partition=partition, ctx=ctx)

    set_here = {key for key in ctx if key.startswith("dataset")} - before
    assert set_here
    assert set_here <= set(DatasetContextHook.provides_context)


def test_dataset_context_hook_exposes_the_k_factor() -> None:
    partition = ExecutionPartition(
        id="events__a__0",
        dataset="a",
        file="a.root",
        source="events",
        part="0",
        start=0,
        stop=10,
    )
    ctx = {
        "datasets": {
            "a": {"name": "a", "eventtype": "mc", "k_factor": 0.926},
            "b": {"name": "b", "eventtype": "mc", "meta": {"k_factor": 1.2}},
        }
    }

    DatasetContextHook().partition_start(partition=partition, ctx=ctx)
    assert ctx["dataset_k_factor"] == 0.926

    other = ExecutionPartition(
        id="events__b__0",
        dataset="b",
        file="b.root",
        source="events",
        part="0",
        start=0,
        stop=10,
    )
    DatasetContextHook().partition_start(partition=other, ctx=ctx)
    assert ctx["dataset_k_factor"] == 1.2


def test_error_report_hook_writes_report(tmp_path, capsys) -> None:
    node = ExecutionNode(
        id="stage.Bad",
        graph_node_id="stage.Bad",
        role="transform",
        impl="hep.define",
        outputs={"stream": "event_stream"},
    )
    hook = ErrorReportHook(ErrorReportParams(max_console_fields=3))

    hook.on_node_error(
        node=node,
        inputs={"stream": ak.Array({f"field_{index}": [index] for index in range(5)})},
        ctx={
            "outdir": str(tmp_path),
            "partition": {"id": "events__dy__0", "file": "dy.root"},
        },
        exc=NameError("missing"),
    )

    output = capsys.readouterr().out
    assert "Runtime error in node stage.Bad" in output
    report_path = (
        tmp_path
        / "reports"
        / "diagnostics"
        / "errors"
        / "stage_Bad"
        / "events__dy__0.json"
    )
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["node_id"] == "stage.Bad"
    assert report["exception"]["type"] == "NameError"


def test_warning_capture_hook_records_warning() -> None:
    hook = WarningCaptureHook()
    node = ExecutionNode(
        id="stage.Warn",
        graph_node_id="stage.Warn",
        role="transform",
        impl="hep.warn",
    )
    ctx = {
        "dataset_name": "dy",
        "partition": {"id": "events__dy__0", "dataset": "dy"},
    }

    with hook.around_node(node=node, inputs={}, ctx=ctx):
        warnings.warn("hello", UserWarning, stacklevel=2)

    assert len(hook.records) == 1
    assert hook.records[0]["message"] == "hello"
    assert hook.records[0]["partition_id"] == "events__dy__0"
    assert ctx["_warnings"] == hook.records


def _plan(*bindings: dict) -> ExecutionPlan:
    return ExecutionPlan(
        registry=CURATOR_HOOK_REGISTRY,
        hooks=resolve_hook_bindings(
            list(bindings), registry_cfg=CURATOR_HOOK_REGISTRY, node_ids=[]
        ),
    )


def test_hook_manager_loads_curator_hooks_and_validates_events() -> None:
    plan = _plan(
        {"kind": "hep.dataset_context", "events": ["run.partition_start"]},
        {"kind": "hep.warning_capture", "events": ["run.around_node"]},
    )

    manager = HookManager.from_plan(plan)

    assert [binding.mode for binding in manager.hooks] == ["augment", "augment"]

    with pytest.raises(ValueError, match=r"hep.dataset_context.*run.before_node"):
        _plan({"kind": "hep.dataset_context", "events": ["run.before_node"]})


def test_curator_hook_modes_and_defaults_come_from_the_classes() -> None:
    plan = _plan(
        {"kind": "hep.dataset_context"},
        {"kind": "hep.error_report"},
        {"kind": "hep.resource_usage"},
        {"kind": "hep.warning_capture", "params": {"always": False}},
    )

    assert {b["kind"]: b["mode"] for b in plan.hooks} == {
        "hep.dataset_context": "augment",
        "hep.error_report": "augment",
        "hep.resource_usage": "observe",
        "hep.warning_capture": "augment",
    }
    params = {b["kind"]: b["params"] for b in plan.hooks}
    assert params["hep.error_report"] == {"max_console_fields": 20, "out": "errors"}
    assert params["hep.warning_capture"] == {"always": False}
    with pytest.raises(ValueError, match=r"hep.warning_capture.*'sometimes'"):
        _plan({"kind": "hep.warning_capture", "params": {"sometimes": True}})


def test_dataset_context_results_are_data_flow_context_symbols() -> None:
    symbols = context_symbols_from_plan(_plan({"kind": "hep.dataset_context"}))

    assert "dataset_name" in symbols
    assert "dataset_is_data" in symbols
    assert "dataset_xs" in symbols


def test_resource_usage_hook_records_time_and_memory_per_partition() -> None:
    partition = ExecutionPartition(
        id="events__dy__0",
        dataset="dy",
        file="dy.root",
        source="events",
        part="0",
        start=0,
        stop=10,
    )
    ctx = {"dataset_name": "dy"}
    hook = ResourceUsageHook()

    hook.partition_start(partition=partition, ctx=ctx)
    ballast = bytearray(50 * 1024 * 1024)  # make the peak visible
    sum(range(200_000))
    del ballast
    hook.partition_end(partition=partition, ctx=ctx, value_store={})

    (record,) = hook.results()["resource_usage"]
    assert record["partition_id"] == "events__dy__0"
    assert record["dataset_name"] == "dy"
    assert record["wall_time_s"] > 0
    assert record["cpu_user_s"] >= 0
    assert record["max_rss_mb"] > 0
    assert record["max_rss_scope"] in {"partition", "process"}


def test_resource_usage_hook_ignores_unstarted_partition() -> None:
    hook = ResourceUsageHook()

    hook.partition_end(partition=None, ctx={}, value_store={})

    assert hook.results() == {"resource_usage": []}


def test_resource_usage_hook_results_reach_usage_summary() -> None:
    partition = ExecutionPartition(
        id="events__dy__0",
        dataset="dy",
        file="dy.root",
        source="events",
        part="0",
        start=0,
        stop=10,
    )
    manager = HookManager(
        [(ResourceUsageHook(), {"run.partition_start", "run.partition_end"})]
    )
    ctx: dict = {}

    manager.partition_start(partition=partition, ctx=ctx)
    manager.partition_end(partition=partition, ctx=ctx, value_store={})
    (item,) = manager.usage_summary()["enabled"]

    assert [r["partition_id"] for r in item["results"]["resource_usage"]] == [
        "events__dy__0"
    ]


def test_resource_usage_hook_records_every_node_and_keeps_the_partition_peak() -> None:
    partition = ExecutionPartition(
        id="events__dy__0",
        dataset="dy",
        file="dy.root",
        source="events",
        part="0",
        start=0,
        stop=10,
    )
    ctx = {"dataset_name": "dy", "partition": {"id": partition.id}}
    hook = ResourceUsageHook()
    node = SimpleNamespace(id="stage.a", impl="hep.define", role="transform")

    hook.partition_start(partition=partition, ctx=ctx)
    hook.before_node(node=node, inputs={}, ctx=ctx)
    ballast = bytearray(80 * 1024 * 1024)
    sum(range(200_000))
    hook.after_node(node=node, inputs={}, outputs=None, ctx=ctx)
    del ballast
    hook.partition_end(partition=partition, ctx=ctx, value_store={})

    results = hook.results()
    (partition_record,) = results["resource_usage"]
    (node_record,) = results["resource_usage_nodes"]
    assert node_record["node_id"] == "stage.a"
    assert node_record["impl"] == "hep.define"
    assert node_record["wall_time_s"] > 0
    assert node_record["peak_rss_mb"] >= node_record["rss_start_mb"]
    assert partition_record["max_rss_mb"] >= node_record["peak_rss_mb"]

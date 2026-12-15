from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import awkward as ak

from fasthep_curator.hooks.schema_snapshot import (
    SchemaSnapshot,
    SchemaSnapshotParams,
    write_schema_snapshot,
)


@dataclass(frozen=True)
class FakeMetadataSchema:
    fields: list[str]
    awkward_type: dict[str, str]
    entry_count: int | None


def test_schema_snapshot_writes_partition_report(tmp_path: Path) -> None:
    target = ak.Array({"Muon_Pt": [[1.0]], "NIsoMuon": [1]})

    result = write_schema_snapshot(
        target,
        node_id="stage.BasicVars",
        out="schema",
        ctx={
            "outdir": str(tmp_path),
            "dataset_name": "dy",
            "partition": {
                "id": "events__dy__0",
                "source": "events",
                "file": "dy.root",
                "part": "0_0",
                "start": 0,
                "stop": 10,
            },
        },
    )

    expected = (
        tmp_path / "reports" / "schema" / "stage_BasicVars" / "events__dy__0.json"
    )
    assert result is not None
    assert result.path == str(expected)
    assert "schema/schema" not in expected.as_posix()
    report = json.loads(expected.read_text(encoding="utf-8"))
    assert report["fields"] == ["Muon_Pt", "NIsoMuon"]
    assert "envelope" not in report
    assert "inspected_python_type" not in report
    assert "envelope" not in result.metadata
    assert report["metadata"]["file"] == "dy.root"
    assert report["metadata"]["start"] == 0
    assert report["metadata"]["stop"] == 10
    assert report["entry_count"] == 1
    assert isinstance(report["awkward_type"], dict)
    assert "awkward_type_full" not in report


def test_schema_snapshot_writes_multiple_partition_reports(
    tmp_path: Path,
) -> None:
    for partition_id in ["events__dy__0", "events__dy__1"]:
        write_schema_snapshot(
            {"events": ak.Array({"Muon_Pt": [[1.0]], "NIsoMuon": [1]})},
            node_id="stage.BasicVars",
            out="schema",
            ctx={
                "outdir": str(tmp_path),
                "dataset_name": "dy",
                "partition": {"id": partition_id},
            },
        )

    reports = sorted((tmp_path / "reports" / "schema").rglob("*.json"))
    assert reports == [
        tmp_path / "reports" / "schema" / "stage_BasicVars" / "events__dy__0.json",
        tmp_path / "reports" / "schema" / "stage_BasicVars" / "events__dy__1.json",
    ]
    assert all("schema/schema" not in path.as_posix() for path in reports)


def test_schema_snapshot_custom_out_is_relative_to_schema_root(
    tmp_path: Path,
) -> None:
    result = write_schema_snapshot(
        {"events": ak.Array({"Muon_Pt": [[1.0]]})},
        node_id="stage.BasicVars",
        out="debug",
        ctx={
            "outdir": str(tmp_path),
            "partition": {"id": "events__dy__0"},
        },
    )

    expected = (
        tmp_path
        / "reports"
        / "schema"
        / "debug"
        / "stage_BasicVars"
        / "events__dy__0.json"
    )
    assert result is not None
    assert result.path == str(expected)


def test_schema_snapshot_accepts_metadata_only_schema(tmp_path: Path) -> None:
    target = FakeMetadataSchema(
        fields=["Muon_pt", "Muon_eta"],
        awkward_type={"Muon_pt": "float[]", "Muon_eta": "float[]"},
        entry_count=1000,
    )

    result = write_schema_snapshot(
        target,
        node_id="read.events",
        out="schema",
        ctx={"outdir": str(tmp_path)},
    )

    assert result is not None
    report = json.loads(Path(result.path).read_text(encoding="utf-8"))
    assert report["fields"] == ["Muon_pt", "Muon_eta"]
    assert report["entry_count"] == 1000
    assert report["awkward_type"] == {
        "Muon_eta": "float[]",
        "Muon_pt": "float[]",
    }


def test_schema_snapshot_does_not_unwrap_single_key_dict(
    tmp_path: Path,
) -> None:
    result = write_schema_snapshot(
        {"events": ak.Array({"x": [1]})},
        node_id="observe.dict",
        out="schema",
        ctx={"outdir": str(tmp_path)},
    )

    assert result is not None
    report = json.loads(Path(result.path).read_text(encoding="utf-8"))
    assert report["python_type"] == "dict"
    assert report["fields"] == ["events"]
    assert "envelope" not in report
    assert "envelope" not in result.metadata


def test_schema_snapshot_first_partition_mode_skips_later_partitions(
    tmp_path: Path,
) -> None:
    result = write_schema_snapshot(
        ak.Array({"x": [1]}),
        node_id="read.events",
        mode="first_partition",
        ctx={
            "outdir": str(tmp_path),
            "dataset_names": ["dy"],
            "dataset_name": "dy",
            "partition": {"part": "0_1"},
        },
    )

    assert result is None
    assert not list(tmp_path.rglob("*.json"))


def test_the_hook_writes_a_report_for_the_node_it_is_bound_to(tmp_path: Path) -> None:
    hook = SchemaSnapshot(SchemaSnapshotParams(out="schema"))
    node = SimpleNamespace(id="stage.Selection", outputs={"stream": "event_stream"})
    outputs = ak.Array({"Muon_Pt": [[1.0]], "NIsoMuon": [1]})

    hook.after(node=node, outputs=outputs, ctx={"outdir": str(tmp_path)})

    report = tmp_path / "reports" / "schema" / "stage_Selection.json"
    assert json.loads(report.read_text(encoding="utf-8"))["fields"] == [
        "Muon_Pt",
        "NIsoMuon",
    ]
    assert hook.results() == {
        "reports": [
            {
                "node": "stage.Selection",
                "path": str(report),
                "fields": ["Muon_Pt", "NIsoMuon"],
            }
        ]
    }


def test_the_hook_takes_the_default_output_of_a_node_with_several(
    tmp_path: Path,
) -> None:
    hook = SchemaSnapshot()
    node = SimpleNamespace(
        id="stage.Cut", outputs={"stream": "event_stream", "cutflow": "cutflow"}
    )
    outputs = {"stream": ak.Array({"pt": [1.0]}), "cutflow": object()}

    hook.after(node=node, outputs=outputs, ctx={"outdir": str(tmp_path)})

    assert hook.results()["reports"][0]["fields"] == ["pt"]

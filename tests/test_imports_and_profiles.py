from __future__ import annotations

import importlib.resources as resources

from hepflow.compiler.profiles import load_profile_config
from hepflow.registry.loaders import load_object
from hepflow.runtime.hooks.loaders import describe_hook

import fasthep_curator


def _profile_text(name: str) -> str:
    return (
        resources.files("fasthep_curator.profiles")
        .joinpath(name)
        .read_text(encoding="utf-8")
    )


def test_import_package() -> None:
    assert fasthep_curator is not None
    assert callable(fasthep_curator.api.inspect_root_tree_schema)


def test_load_profile_resources() -> None:
    assert "hep.schema_snapshot" in _profile_text("registry.yaml")
    assert "hep.dataset_context" in _profile_text("default_context.yaml")
    assert "hep.warning_capture" in _profile_text("runtime_diagnostics.yaml")
    assert "hep.resource_usage" in _profile_text("resource_usage.yaml")
    assert "run.before_node" in _profile_text("resource_usage_nodes.yaml")


def test_load_hook_objects() -> None:
    hook_impl = load_object("fasthep_curator.hooks.dataset_context:DatasetContextHook")
    snapshot_impl = load_object("fasthep_curator.hooks.schema_snapshot:SchemaSnapshot")
    compile_hook_impl = load_object(
        "fasthep_curator.compile_hooks.root_tree_metadata:RootTreeMetadata"
    )

    description = describe_hook(hook_impl)
    assert description.name == "hep.dataset_context"
    assert description.events == ("run.partition_start",)
    assert "dataset_name" in description.provides_context
    assert callable(hook_impl)
    snapshot = describe_hook(snapshot_impl)
    assert snapshot.name == "hep.schema_snapshot"
    assert snapshot.mode == "observe"
    assert snapshot.scopes == ("node",)
    assert snapshot.events == ("run.after_node",)
    assert snapshot.reads_data is False
    compile_description = describe_hook(compile_hook_impl)
    assert compile_description.name == "dataset_metadata.root_tree"
    assert compile_description.events == ("compile.after_datasets",)
    assert compile_description.provides_artifacts == ("dataset_metadata",)


def test_flow_loads_qualified_curator_profiles(tmp_path) -> None:
    registry = load_profile_config(
        "fasthep_curator:registry",
        project_root=tmp_path,
    )
    context = load_profile_config(
        "fasthep_curator:default_context",
        project_root=tmp_path,
    )
    diagnostics = load_profile_config(
        "fasthep_curator:runtime_diagnostics",
        project_root=tmp_path,
    )

    assert "hep.dataset_context" in registry["registry"]["hooks"]
    assert "dataset_metadata.root_tree" in registry["registry"]["hooks"]
    assert registry["hooks"] == [{"kind": "dataset_metadata.root_tree"}]
    assert context["hooks"] == [
        {"kind": "hep.dataset_context", "events": ["run.partition_start"]}
    ]
    assert {hook["kind"] for hook in diagnostics["hooks"]} == {
        "hep.error_report",
        "hep.warning_capture",
    }


def test_flow_loads_resource_usage_profile(tmp_path) -> None:
    usage = load_profile_config(
        "fasthep_curator:resource_usage",
        project_root=tmp_path,
    )

    assert usage["hooks"] == [
        {
            "kind": "hep.resource_usage",
            "events": ["run.partition_start", "run.partition_end"],
        }
    ]

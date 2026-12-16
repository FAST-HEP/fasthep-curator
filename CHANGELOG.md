# Changelog

All notable changes to this project are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). This project uses
calendar versioning (`YYYY.MM.N`) rather than semantic versioning.

Release sections are generated from the commit messages (`git-cliff`, rules in
[FAST-HEP/.github](https://github.com/FAST-HEP/.github/blob/main/docs/commit-convention.md)) when a
release is prepared. Do not edit them by hand, and do not add entries under `## [Unreleased]`: it
stays empty.

## [Unreleased]

## [2026.12.2] - 2026-12-16

### Added

- **Breaking**: **compile**: Bind dataset_metadata.root_tree as a flow Hook (2026-12-15)
- **hooks**: Expose the dataset k-factor in the dataset context (2026-12-11)
- **Breaking**: **hooks**: Move the branches and schema snapshot observers to observe hooks (2026-12-15)
- **hooks**: Record every node in the resource usage hook (2026-12-15)

### Changed

- **Breaking**: **hooks**: Build the execution hooks on the Flow Hook class (2026-12-14)
- **hooks**: Derive the hook parameters from HookParams (2026-12-14)

## [2026.12.1] - 2026-12-11

### Added

- **observers**: Declare that the schema snapshot does not read events (2026-12-02)
- **products**: Register schema snapshot and comparison persistence capabilities (2026-11-26)
- **Breaking**: **specs**: Declare the execution scope of transforms without an event stream (2026-11-24)

### Changed

- **Breaking**: **observers**: Stop setting the artifact format on results (2026-11-26)
- **Breaking**: **persistence**: Store schema products through flow's payload helper (2026-12-09)
- **products**: Materialize schema products through the flow recipe (2026-12-10)
- **Breaking**: **profiles**: Drop payload_roles and fidelity from the persistence capabilities (2026-12-09)
- **Breaking**: **schema-snapshot**: Drop the data-envelope unwrap, the envelope block and inspected_python_type (2026-11-05)

### Fixed

- **products**: Refuse what JSON would change in a schema product (2026-11-26)
- **tests**: Import context_symbols_from_plan from hepflow.compiler.stream_flow (2026-12-04)

## [2026.10.1] - 2026-10-26

### Added

- A `hep.resource_usage` hook recording per-partition wall-clock time, CPU time and peak RSS.
- A warning when resolving a dataset's entry count would require reading many files.

### Changed

- Dataset entry counts are resolved from recorded `nevents` metadata first, falling back to reading
  files only when that metadata is missing.

### Fixed

- The schema-snapshot observer now correctly returns `None` for a skipped first-partition snapshot
  instead of an invalid value.

## [2026.08.1] - 2026-08-19

### Added

- Public `.api` surface exposed under the package's top-level `__all__`.
- Schema outputs and a supporting API for CLI consumers.
- Schema comparison.
- Shared counters supported in schema validation.
- A `root_tree_metadata` compile hook that can read dataset schema from `metadata_schema` when
  present.

### Changed

- Compile hooks now follow the generic component-spec contract, aligning hook specs with the rest
  of the registry.
- Standardised terminology across hook/spec parameters: `inputs` → `input`, `outputs` → `result`.

### Fixed

- Removed duplicated schema entries appearing in the output path.

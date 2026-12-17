# Changelog

## [Unreleased]

## [0.1.0]

First release, replacing genai-tk's built-in `cli init` scaffolder.

- Single Copier template with conditional parts: project type (agent / workflow / both), genai-graph,
  extras, LLM provider preset, skill tiers, IDE instruction files, Docker, CI.
- Dependency sources: pinned git refs or local editable sibling checkouts.
- Skills are declared in `skills.yaml` and installed by `cli skills sync` (hash-locked, drift check).
- Provider/model registries loaded from the installed genai-tk via `package:` `:merge:` entries.
- Post-generation tasks: `uv sync`, skills sync, models.dev cache, `cli info doctor`.
- `genai-new` wrapper: presets, git-identity and sibling-checkout detection, pre-flight checks,
  `update` (3-way merge, change answers) and `doctor`.

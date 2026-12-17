# ai-tk-graph-copier

[Copier](https://copier.readthedocs.io) template (plus a thin `genai-new` CLI) to create **and keep up to date**
projects built on [genai-tk](https://github.com/tclatos/genai-tk) and, optionally,
[genai-graph](https://github.com/tclatos/genai-graph). Inspired by
[linkml-project-copier](https://github.com/linkml/linkml-project-copier).

## Create a project

```bash
# With the wrapper (presets, environment checks, smart defaults)
uvx --from git+https://github.com/tclatos/ai-tk-graph-copier genai-new new my-app

# Or with plain Copier
uvx copier copy --trust gh:tclatos/ai-tk-graph-copier my-app
```

`--trust` is required because the template runs setup tasks after generation:
`uv sync`, `uv run cli skills sync`, a models.dev cache refresh and `uv run cli info doctor`
(disable with `--skip-setup` or `-d run_setup=false`).

Non-interactive example:

```bash
genai-new new my-app --preset graph --defaults \
  -d llm_provider=openai -d 'extras=[streamlit, docling, linkml]' -d use_docker=true
```

### Presets (`genai-new presets`)

| Preset | Pre-selected answers |
|---|---|
| `agent` | agent profiles, example tool, getting-started skill |
| `workflow` | Prefect flow + `WorkflowConfig` with YAML profiles |
| `graph` | agents + workflows + genai-graph (docgraph, bench, adapter) |
| `custom` | nothing — answer every question |

### Questions

| Question | Effect |
|---|---|
| `project_name`, `package_name`, `description`, author | identity (author defaults from `git config`) |
| `project_type` | `agent` / `workflow` / `both` |
| `with_graph` | adds genai-graph, its CLI commands, `docgraph.yaml`, `bench.yaml`, benchmark adapter |
| `dep_source` | `git` (pinned `genai_tk_ref` / `genai_graph_ref`) or `local` editable sibling checkouts (`siblings_dir`); the wrapper picks `local` automatically when it finds a `genai-tk` checkout nearby |
| `extras` | genai-tk extras (streamlit, docling, deerflow, aio-sandbox, nlp, linkml, …) — forwarded to genai-graph when relevant |
| `llm_provider` | default / fast / embeddings models in the `local` profile and the API key in `.env.example` |
| `skill_tiers` | which bundled skill tiers `cli skills sync` installs |
| `ide` | instruction files for Copilot, Claude Code, Cursor (AGENTS.md is always generated) |
| `use_docker`, `use_ci` | Dockerfile + recipes, GitHub Actions workflow |
| `run_setup` | run the post-generation setup tasks |

## Keep a project up to date

Answers are stored in the generated `.copier-answers.yml`. Template improvements are applied with a
3-way merge that preserves your edits:

```bash
genai-new update                       # = copier update --trust --defaults
genai-new update -d 'extras=[streamlit, docling]'   # change an answer
genai-new update --ask llm_provider    # re-ask one question
genai-new doctor                       # tools, checkouts, `cli info doctor`, `cli skills sync --check`
```

Updates are a 3-way merge (old template render → your project → new template render): edited or deleted
example files stay as you left them; enabling a feature later (e.g. `-d project_type=both`) adds its files.

## How skills work

Generated projects declare skill **sources** in `skills.yaml` instead of copying skills at scaffold time:

```yaml
sources:
  - package: genai_tk
    tiers: [runtime, development, governance]
  - package: genai_graph
    tiers: [runtime, development, governance]
```

`uv run cli skills sync` copies them to `skills/<tier>/`, records a content hash per skill, refreshes
untouched copies when the packages change, keeps locally edited ones (unless `--force`), and
`--check` fails CI on drift. Project skills go to `skills/custom/`.

## Generated config

`config/app_conf.yaml` loads the provider/model registries straight from the installed genai-tk
(`package:genai_tk/default_config/providers` in `:merge:`), so model definitions follow the genai-tk
version instead of being copied into each project.

## Developing the template

```bash
just test        # render matrix + wrapper tests (fast)
just test-e2e    # generate a project against ../genai-tk, uv sync, run its tests (slow)
just try         # render into /tmp/try-app with defaults
```

Release: tag `vX.Y.Z` — `copier copy/update` use the latest tag by default.

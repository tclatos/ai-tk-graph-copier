# AGENTS.md — ai-tk-graph-copier

Copier template (`copier.yml` + `template/`) and the `genai-new` wrapper (`src/ai_tk_graph_copier/`).

## Commands

```bash
uv sync
just test       # fast: render matrix + CLI tests
just test-e2e   # slow: real project against ../genai-tk (needs sibling checkouts)
just lint
```

## Rules

- Templates are Jinja files ending in `.jinja`; conditional files/dirs use templated names
  (`{% if cond %}name{% endif %}`) — an empty rendered name skips the file.
- Generated Python must stay ruff-clean (line length 120): `test_generated_code_is_lint_clean` enforces it.
  genai_tk imports belong to the third-party import block.
- `justfile.jinja`: escape just's own `{{ }}` with `{% raw %}`.
- Model IDs / env vars in `copier.yml` must exist in genai-tk's `config/providers/*.yaml`.
- New question → update README "Questions" table, add a render test, bump CHANGELOG.
- Do not `_exclude` example code on update: the 3-way merge already preserves user edits/deletions, and
  excluding breaks enabling a feature later.
- Wrapper code: Python 3.12+, Pydantic models, typer + rich, absolute imports.

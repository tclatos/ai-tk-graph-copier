default:
    @just --list

# Fast tests: template render matrix + wrapper CLI
test *args:
    uv run pytest {{ args }}

# Slow end-to-end test against ../genai-tk (uv sync + generated project's tests).
# basetemp lives next to the uv cache so packages are hard-linked, not copied to a (small) tmpfs.
test-e2e:
    uv run pytest -m slow --basetemp="${XDG_CACHE_HOME:-$HOME/.cache}/ai-tk-graph-copier-e2e"

lint:
    uv run ruff check .
    uv run ruff format --check .

fmt:
    uv run ruff format .
    uv run ruff check --fix .

# Render the template into /tmp/try-app with defaults (no setup tasks)
try *args:
    rm -rf /tmp/try-app
    uv run copier copy --trust --defaults -d project_name="Try App" -d run_setup=false {{ args }} . /tmp/try-app

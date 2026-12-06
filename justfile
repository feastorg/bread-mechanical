# Project task runner: the case library (src/bread_case). The OpenSCAD case (slice-case/) keeps its own tools
# until it is retired (#32).

set dotenv-load := false

py := "src tests tools"

# Default: show available recipes
default:
    @just --list

# Install dependencies into the project venv
setup:
    uv sync --locked

# Format code (mutates working tree; use locally)
fmt:
    uv run ruff format {{py}}

# Verify formatting (non-mutating; use in CI)
fmt-check:
    uv run ruff format --check {{py}}

# Run linters
lint:
    uv run ruff check {{py}}

# Format + lint (non-mutating; safe for CI)
check: fmt-check lint

# Unit tests, then the partspec contract on the S template case
test:
    uv run pytest -q
    just contract

# The partspec contract (tests/contract/spec.py): every s_* target
contract:
    uv run partspec check $(uv run python -c "import ast; print(' '.join('tests/contract/spec.py:' + n.name for n in ast.parse(open('tests/contract/spec.py').read()).body if isinstance(n, ast.FunctionDef) and n.name.startswith('s_')))") --quiet

# Compare the library's parts with the OpenSCAD case (needs openscad; local only, until #32)
parity *args:
    uv run python -I tools/parity.py {{args}}

# Remove build artifacts
clean:
    rm -rf tests/contract/outputs

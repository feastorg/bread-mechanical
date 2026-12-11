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

# The partspec contract (tests/contract/spec.py): every target in its TARGETS, S and L templates
contract:
    uv run partspec check $(uv run python -c "import sys; sys.path.insert(0, 'tests/contract'); import spec; print(' '.join('tests/contract/spec.py:' + n for n in spec.TARGETS))")

# The backplane part's contract (slice-case/design/backplane/spec.py; needs openscad): the part, its probes, and the
# library's S and L cases in every slot, which must not touch it
backplane:
    cd slice-case/design/backplane && uv run partspec check spec.py:backplane spec.py:stand_foot spec.py:probe_loaf spec.py:probe_above spec.py:clash_s spec.py:clash_s_t14 spec.py:clash_s_t18 spec.py:clash_l --out out

# Compare the library's parts with the OpenSCAD case (needs openscad; local only, until #32)
parity *args:
    uv run python -I tools/parity.py {{args}}

# Remove build artifacts
clean:
    rm -rf tests/contract/outputs

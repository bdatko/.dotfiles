set shell := ["bash", "-euo", "pipefail", "-c"]
set positional-arguments

# List available recipes
[private]
default:
    @just --list

# ── Bootstrap ─────────────────────────────────────────────────

# Install Homebrew, stow, and uv on a new machine (does not require just)
[group('bootstrap')]
bootstrap:
    ./install

# ── Stow ──────────────────────────────────────────────────────

# Restow every package listed in stow-packages
[group('stow')]
stow:
    ./stow-all.py

# Simulate stow and report conflicts without touching $HOME
[group('stow')]
stow-check:
    ./stow-all.py -n -v

# Forward arbitrary flags to stow: just stow-args -- -n -v
[group('stow')]
stow-args *ARGS:
    #!/usr/bin/env bash
    set -euo pipefail
    if [[ ${1-} == "--" ]]; then
        shift
    fi
    ./stow-all.py "$@"

# ── Verify ────────────────────────────────────────────────────

# Check that declared brew packages are installed
[group('verify')]
check-brew:
    ./check-brew.py

# Also fail on undeclared or unprovisionable packages
[group('verify')]
check-brew-strict:
    ./check-brew.py --strict

# List declared and ignored packages
[group('verify')]
check-brew-verbose:
    ./check-brew.py -v

# Run the tmux config test suite
[group('verify')]
test:
    uv run tests/tmux.py

# Also compare the running tmux server version
[group('verify')]
test-live:
    uv run tests/tmux.py --live

# Run the install-script generator tests
[group('verify')]
test-generator:
    uv run tests/brew_install.py -v

# Run the babo installer tests
[group('verify')]
test-babo:
    uv run tests/babo.py -v

# Everything CI would run
[group('verify')]
verify: lint stow-check check-brew test test-babo test-generator

# ── Lint ──────────────────────────────────────────────────────

# Format the justfile and Python tooling
[group('lint')]
fmt:
    just --fmt
    ruff format stow-all.py check-brew.py tests/tmux.py tests/brew_install.py tests/babo.py tests/_just.py scripts/dot-local/scripts/babo

# Check formatting and lint the Python tooling
[group('lint')]
lint:
    just --fmt --check
    ruff check stow-all.py check-brew.py tests/tmux.py tests/brew_install.py tests/babo.py tests/_just.py scripts/dot-local/scripts/babo
    ruff format --check stow-all.py check-brew.py tests/tmux.py tests/brew_install.py tests/babo.py tests/_just.py scripts/dot-local/scripts/babo

# Apply safe lint fixes and reformat
[group('lint')]
lint-fix:
    just --fmt
    ruff check --fix stow-all.py check-brew.py tests/tmux.py tests/brew_install.py tests/babo.py tests/_just.py scripts/dot-local/scripts/babo
    ruff format stow-all.py check-brew.py tests/tmux.py tests/brew_install.py tests/babo.py tests/_just.py scripts/dot-local/scripts/babo

# ── Packages ──────────────────────────────────────────────────

# Show what babo would install
[group('packages')]
packages-check:
    ./scripts/dot-local/scripts/babo install --dry-run --target-dir "${BABO_TARGET_DIR:-$HOME/.local/share/install-scripts/}"

# Install every package script with babo
[group('packages')]
packages:
    ./scripts/dot-local/scripts/babo install --target-dir "${BABO_TARGET_DIR:-$HOME/.local/share/install-scripts/}"

# Seed an install script from history (see brew_install.awk's usage header)
[group('packages')]
new-install-script PICK DRY_RUN='1':
    #!/usr/bin/env bash
    set -euo pipefail
    # HISTORY overrides ~/.zsh_history.
    history="${HISTORY:-$HOME/.zsh_history}"
    # brew_install.awk expects "NUMBER command"; zsh writes ": <start>:<elapsed>;command".
    # LC_ALL=C: history files can contain non-UTF-8 bytes.
    LC_ALL=C sed -E -e 's/^: [0-9]+:[0-9]+;/0 /' -e 's/^[[:space:]]+//' \
        -e '/^[0-9]+[[:space:]]/!s/^/0 /' "$history" |
        (cd install-scripts/dot-local/share/install-scripts &&
            LC_ALL=C awk -v pick={{ quote(PICK) }} -v dry_run={{ quote(DRY_RUN) }} \
                -f {{ quote(justfile_directory() + "/brew_install.awk") }})

# ── Maintenance ───────────────────────────────────────────────

# Pull this repo and update submodules
[group('maintenance')]
pull:
    git pull --ff-only
    git submodule update --init --recursive

# Update the nvim submodule to upstream HEAD
[group('maintenance')]
nvim-update:
    git submodule update --remote nvim/dot-config/nvim

# Refresh the machine after pulling
[group('maintenance')]
update: pull stow lint check-brew test

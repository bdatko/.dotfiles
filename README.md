# .dotfiles

macOS dotfiles managed with [GNU Stow](https://www.gnu.org/software/stow/).
Everything here is plain text; secrets and machine identity live in untracked
`*.local` files.

## Layout

A Stow **package** is a top-level directory. Dot-prefixed names are written
`dot-…` and `--dotfiles` turns them back into `.…` at the target.

| Package | Stows into | Contents |
| --- | --- | --- |
| `alacritty` | `~/.config/alacritty` | terminal config |
| `git` | `~/.config/git` | global gitignore |
| `gitconfig` | `~/.gitconfig` | shared git config (identity comes from `~/.gitconfig.local`) |
| `install-scripts` | `~/.local/share/install-scripts` | one script per package, run by `babo` (stowed by `scripts`) |
| `opencode` | `~/.config/opencode` | skills, global `AGENTS.md`, miller MCP config |
| `scripts` | `~/.local/scripts` | small shell utilities and `babo`, the install-script runner |
| `starship` | `~/.config/starship.toml` | prompt tuning (nodejs segment off, longer command timeout) |
| `tmux` | `~/.config/tmux` | tmux config |
| `zsh` | `~/.zshrc`, `~/.zprofile` | zsh config |

Intentionally **not** stowed by default:

- `nvim` — it conflicts with a real `~/.config/nvim` clone (see below).
- `jupyter` — valid package, not currently used.
- `tests` — harness, not a package.

`stow-packages` is the source of truth for what gets stowed. GNU Stow does not
discover packages on its own, so every package must be listed there. (GNU Stow
has called them "packages" since 2.0; "modules" is the old term.)

## New machine

### 1. Clone the repo

```bash
git clone --recurse-submodules https://github.com/bdatko/.dotfiles.git ~/.dotfiles
cd ~/.dotfiles

# Read the bootstrap before running it.
less install
```

HTTPS works without SSH keys on a fresh machine. Switch the remote to SSH later
if you want to push:

```bash
git remote set-url origin git@github.com:bdatko/.dotfiles.git
```

### 2. Homebrew, Stow, and uv

```bash
cd ~/.dotfiles
./install
```

`install` downloads Homebrew's upstream installer to a temporary file and runs
it from disk, appends `brew shellenv` to `~/.zprofile.local` (idempotently),
and installs `stow` and `uv`. `uv` is a bootstrap prerequisite because
`./stow-all.py`, `check-brew.py`, the tests, and the stowed `babo` script all
run on it, so it cannot be provisioned by an install script.

### 3. Shell PATH

Put Homebrew on `PATH` in this shell before continuing — open a new terminal,
or run:

```bash
eval "$(/opt/homebrew/bin/brew shellenv)"
```

### 4. Stow

```bash
# Stow refuses to overwrite a real ~/.zprofile.
[ -e ~/.zprofile ] && [ ! -L ~/.zprofile ] && mv ~/.zprofile ~/.zprofile.bak

cd ~/.dotfiles
./stow-all.py -n -v   # simulate
./stow-all.py         # apply
```

`./stow-all.py` runs `stow -R --dotfiles` for every package in
`stow-packages`; extra flags are forwarded to Stow (`--dry-run` is sugar for
`-n`). `--root DIR` restows a different stow directory's own
`stow-packages` manifest (default: this repository), so a machine-local
stow tree kept outside this repository can reuse the same runner.

### 5. Packages

Stow links `scripts/` to `~/.local/scripts`, so after step 4 `babo` is on
`PATH` (open a new shell, or use `~/.local/scripts/babo` directly until then).
The zsh config also adds `~/.local/bin`, where `uv tool` and pipx put
executables.
Install scripts are executed with babo:

```bash
babo install --dry-run --target-dir ~/.local/share/install-scripts/
babo install --target-dir ~/.local/share/install-scripts/

# One package at a time (PICK is a Python regex on the script name stem):
babo install --target-dir ~/.local/share/install-scripts/ gopls
babo install --target-dir ~/.local/share/install-scripts/ 'gopls|ruff'
```

Babo runs every executable file in the target directory and skips the rest, so
adding a script is all that is needed. It honours `BABO_TARGET_DIR`.

This step also installs `just` (`just.sh`). From here on, `just` is the command
index described under **Task runner** below.

### 6. Verify

```bash
cd ~/.dotfiles
just verify
```

That runs the stow dry-run, lint, `check-brew.py`, the tmux tests, the babo
installer tests, and the install-script generator tests.

## Task runner

`just` is installed with the packages in step 5. Run `just` or `just --list`
to see every recipe and its doc comment; the recipes live in the repository's
`justfile` (repo tooling, not a stow package). The stable entry points:

| Recipe | What it does |
| --- | --- |
| `just bootstrap` | Install Homebrew, stow, and uv (same as `./install`) |
| `just stow-check` / `just stow` | Simulate / apply stow |
| `just verify` | Stow dry-run + lint + brew check + tmux, babo, generator, hygiene, and stow-all tests |
| `just packages` | Run install scripts with babo |
| `just update` | Pull + submodule + restow + checks |

The raw commands in the steps above remain the supported path on a machine that
does not have `just` yet.

## Download trust model

Nothing is executed from a pipe. The dotfiles arrive via `git clone`, `uv`
comes from Homebrew, and `install` downloads Homebrew's upstream installer to a
temporary file before running it. The only other download is the Alacritty
fallback, which pins a version and verifies the release's SHA256 before
mounting it.

Residual assumptions:

- The Homebrew installer is fetched from upstream `HEAD` and is not checksummed
  here. Pinning it would be misleading, because the installer clones
  `Homebrew/brew` at `HEAD` anyway.
- Commits in this repo are not signed, so a clone can be inspected but not
  cryptographically attributed.
- The Alacritty fallback intentionally bypasses Gatekeeper: the cask is
  disabled for `fails_gatekeeper_check`, and `curl` downloads are not
  quarantined. The digest proves it is the exact GitHub artifact, not that
  Apple trusts it.

## Machine-local files

These are untracked (`.gitignore` contains `*.local`) and must be created by
hand on each machine. The README deliberately does not include their contents.

| File | Purpose |
| --- | --- |
| `~/.gitconfig.local` | default `user.name` / `user.email`, included by the tracked git config |
| `~/.gitconfig-personal` | identity and overrides for `~/personal/` and `~/.dotfiles/` |
| `~/.gitconfig-work` | identity and overrides for `~/work/` |
| `~/.zprofile.local` | machine-only login-shell setup (secret env, brew shellenv) |
| `~/.dotfiles/brew-ignore.local` | machine-specific brew packages ignored by `check-brew.py`, in addition to `brew-ignore` |

Machine- or employer-specific packages, install scripts, and stow packages
belong outside this repository entirely, in a tree this repo never
references. `./stow-all.py --root DIR` exists so such a sibling tree can
reuse this runner with its own `stow-packages`; `brew-ignore.local` is the
only place machine-specific *names* may appear inside this tree.

`git clean -xfd` in this repository would delete untracked `*.local` files
(such as `brew-ignore.local`); pair it with `-e '*.local'` if you ever need
both.

`~/.gitconfig.local` is not just a backup. The tracked config sets
`user.useConfigOnly = true`, so git refuses to guess an identity. Repos outside
the three `includeIf` paths — `~/.config/nvim` is one — get their identity from
`~/.gitconfig.local`.

Precedence:

1. `~/.gitconfig.local` supplies the fallback identity.
2. `[includeIf]` blocks in `~/.gitconfig` override it inside `~/personal/`,
   `~/work/`, and `~/.dotfiles/`.
3. Everything else keeps the fallback.

## Pre-commit hook

`githooks/pre-commit` runs the hygiene suite at commit time, so a forced
`git add -f anything.local` — or a broken `*.local` ignore rule — fails
the commit instead of surfacing in a public push. `./install` wires git to
the directory on a new machine; on an existing clone one recipe does the
same:

```bash
just hooks   # git config core.hooksPath <repo>/githooks
```

The setting is repo-local (`.git/config`). It is never `--global`, which
would hijack the hooks of every repository on the machine. Until the
wiring runs, `just test-hygiene` reports `hook-wiring == WARN` (never a
FAIL, so a pre-bootstrap clone still passes).

## Git credentials (OAuth)

The tracked `~/.gitconfig` enables the OAuth helper globally, last in the chain:

```ini
[credential]
    helper = oauth
```

macOS already contributes `osxkeychain` from the system git config, so the
effective chain is `osxkeychain` (storage) then `oauth` (generator). The OAuth
helper must come last; see the **OAuth** section of
[`gitcredentials(7)`](https://git-scm.com/docs/gitcredentials#_oauth).

[`git-credential-oauth`](https://github.com/hickford/git-credential-oauth) is
recommended by git's own documentation. It requires git ≥ 2.45 for refresh
token storage and is installed by `install-scripts/…/git-credential-oauth.sh`.

Caveats:

- **Do not run `git credential-oauth configure`.** It writes to `~/.gitconfig`,
  which is a symlink into this repo, and would dirty the working tree. Edit the
  tracked file instead.
- **Do not use `git config --global` for machine-specific values**, for the same
  reason. Put them in `~/.gitconfig.local` or another untracked file.
- To clear a stale credential:
  `printf "protocol=https\nhost=gitlab.com\n" | git credential reject`.
- Check where helpers come from:
  `git config --show-origin --get-all credential.helper`.

## Neovim

There are two mutually exclusive shapes; pick one per machine.

**Shape A — stow it.** Remove `nvim` from the "not listed" section of
`stow-packages` and run `./stow-all.py`. `~/.config/nvim` becomes a symlink
into `nvim/dot-config/nvim`, which is a git submodule pinned by this repo.

**Shape B — keep a real clone.** This machine uses Shape B:
`~/.config/nvim` is its own clone, and `nvim/dot-config/nvim` merely records
the commit. Updating the submodule does not change the live config; push from
`~/.config/nvim` directly.

Update the pinned submodule:

```bash
git -C ~/.dotfiles submodule update --remote nvim/dot-config/nvim
```

## Alacritty

The `alacritty` homebrew-cask is disabled because it does not pass the macOS
Gatekeeper check, and Homebrew 7 removed `--no-quarantine`. `alacritty.sh`
prefers the cask when Homebrew can provision it; otherwise it downloads a
pinned upstream release, verifies the SHA256 published for that asset, checks
that the bundle identifier is `org.alacritty`, and copies `Alacritty.app` into
`/Applications` (no elevation needed). Because the download uses `curl`, the
app is not quarantined — this intentionally bypasses Gatekeeper, the same net
effect as the old `--no-quarantine` flag. The script carries
`# check-brew: allow-unavailable` so `check-brew.py` does not flag the
intentionally disabled cask.

To bump the fallback, update `ALACRITTY_VERSION` and `ALACRITTY_SHA256` in
`alacritty.sh`. The digest is the asset's `sha256` from GitHub's release API.

## tmux

Config lives in `tmux/dot-config/tmux/tmux.conf` and is stowed as
`~/.config/tmux/tmux.conf`. `terminal-features` is set with a complete list in
a single idempotent `set -s`, so reloading never duplicates entries.

Tests run against a throwaway socket, never the default server:

```bash
uv run tests/tmux.py           # all checks
uv run tests/tmux.py --live    # also compare the running server version
uv run tests/tmux.py -o features -o idempotence
```

Output is one `== <check> == PASS|FAIL` line per check; the exit status is
nonzero on failure.

## OpenCode

The `opencode` package stows the hand-authored config — `skills/`, `AGENTS.md`,
and `opencode.jsonc` — into `~/.config/opencode/`. That directory stays a real
directory: `service.json` (a credential) and the npm artifacts opencode writes
there (`node_modules`, `package*.json`) are machine-local and never enter this
repo. `skills/` folds into a single symlink, so adding a skill needs no restow;
editing one after stowing dirties this working tree by design, the same caveat
as `~/.gitconfig`.

`opencode.jsonc` wires up the miller MCP server (`mlr mcp`); miller is
provisioned by `install-scripts/…/miller.sh`. The `opencode` binary itself is
deliberately not provisioned (see `brew-ignore`).

## Checks

```bash
just verify                # all checks
just stow-check            # no stow conflicts
just lint                  # justfile + Python formatting and lint
just check-brew            # declared packages are installed
just check-brew-verbose    # also list what each file declares
just check-brew-strict     # also fail on undeclared or unprovisionable packages
just test                  # tmux config
just test-hygiene          # the *.local convention holds (also run pre-commit)
just test-stow             # stow-all.py contract tests
```

Without `just`, the equivalents are `./stow-all.py -n -v`, `./check-brew.py`,
`uv run tests/tmux.py`, and `uv run tests/hygiene.py`.

`check-brew.py` compares `brew install` lines in `install-scripts/` and
`install` against `brew list --formula` and `brew list --cask`. Personal
packages that should not be provisioned are listed in `brew-ignore` (fnmatch
globs work); machine- or employer-specific ones go in the untracked
`brew-ignore.local`, which is read in addition and never enters this
repository's history. It also warns when a declared package cannot be installed on a
fresh machine — disabled or deprecated, or removed from every tap and left as
a keg-local formula. `--strict` turns that warning into a failure. A script
that intentionally installs such a package out-of-band can opt out with
`# check-brew: allow-unavailable`.

## Pinned packages

Some packages track the version this config is tested against. They are pinned
with `brew pin`, which stops `brew upgrade` — even when the formula is named
explicitly. `neovim.sh` installs only when the formula is missing and
re-asserts the pin, because `brew install` would otherwise upgrade an outdated
formula despite the pin.

| Package | Version |
| --- | --- |
| `neovim` | 0.12.6 |

Update deliberately:

```bash
brew unpin neovim
brew upgrade neovim
# bump `expected` in neovim.sh, then:
brew pin neovim
```

## Adding a package

1. Create a top-level directory and name files `dot-…` for dotfiles, e.g.
   `mytool/dot-config/mytool/config.toml`.
2. Add `mytool` to `stow-packages`.
3. `just stow-check`, then `just stow`.
4. For system packages, add `install-scripts/dot-local/share/install-scripts/mytool.sh`
   with the standard header (`#!/usr/bin/env bash`, blank line,
   `set -euo pipefail`, blank line), make it executable, and run
   `just check-brew`. The runner is `scripts/dot-local/scripts/babo` (stowed
   as `~/.local/scripts/babo`). See **Seeding install scripts** to generate a
   stub from shell history.

## Seeding install scripts

`just new-install-script` turns matching `brew install` commands from shell
history into `install-scripts/` stubs. It is a dry run by default; pass `0` as
the second argument to write. The first argument is an awk regex matched
against the command before wrappers are stripped, and
`HISTORY=/path/to/history` overrides `~/.zsh_history`.

```bash
just new-install-script fd            # show what would be written
just new-install-script fd 0          # write fd.sh
just new-install-script 'tap/' 1      # preview every tap-qualified install
```

Generated files use the standard header and are only rewritten when they are
missing or contain a single command; comments, conditionals, or extra commands
mark a script hand-maintained, and it is skipped. Repeats in history produce a
single file (reported as `(xN)`, with the original line as `from:` when the
first occurrence had wrappers), and only lines that begin with `brew install`
are used, after leading `sudo`, `command`, `env`, and `NAME=value` assignments
are stripped. A command that still contains `sudo` later in the line is skipped,
since scripts run unattended. If two or more commands would produce the same
script name, all are reported and none is written; rerun with a regex that
matches only the one you want.

For the raw `awk -f` interface (input format, `pick` / `dry_run`, filename
rules), see the usage header in `brew_install.awk` at the repo root. It is
repo tooling, not a stow package, so it is not on `PATH`.

## Updating

```bash
just update
```

That pulls (fast-forward only), updates submodules, restows, lints, checks brew
packages, and runs the tmux tests. If a new install script appeared, run
`just packages` (or pass its name to `babo install` to install just that one).

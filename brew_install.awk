#!/usr/bin/awk -f
#
# Turn `brew install` lines from shell history into install-scripts stubs.
#
# Preferred (normalizes zsh history and writes into the package directory):
#     just new-install-script REGEX [DRY_RUN]
#
# Raw (writes ./<leaf>.sh into the current directory, so cd into
# install-scripts/dot-local/share/install-scripts/ first):
#     awk -v pick=REGEX -v dry_run=0 -f brew_install.awk [history-file]
#
# Input
#   One command per line, prefixed by a history number: the first field is
#   stripped before the line is processed. zsh writes
#   `: <epoch>:<elapsed>;command`, so normalize it first:
#     LC_ALL=C sed -E -e 's/^: [0-9]+:[0-9]+;/0 /' \
#         -e 's/^[[:space:]]+//' -e '/^[0-9]+[[:space:]]/!s/^/0 /' ~/.zsh_history
#   Feed bare `brew install` lines; chained commands without `sudo` are copied
#   verbatim and named after their last token (see Behaviour).
#
# Options (-v assignments)
#   -v pick=REGEX   awk regex matched against the command before wrappers are
#                   stripped; empty or 0 = all.
#   -v dry_run=N    0 writes files; absent or any other value only reports.
#
# Behaviour
#   - Only lines that begin with `brew install` are used, so
#     `history | grep brew install` and typos that merely mention the phrase
#     are skipped. Leading `sudo`, `command`, `env`, and `NAME=value`
#     assignments are stripped first, so `sudo brew install foo` seeds the
#     bare `brew install foo`.
#   - A wrapper still present later in the line (`brew install a && sudo brew
#     install b`) is rejected: a seeded script runs unattended and cannot
#     prompt for a password.
#   - A trailing `--cask` is moved in front of its argument.
#   - Each command is written once, even if it appears repeatedly.
#   - If two or more commands map to one script name (`brew install foo` and
#     `brew install --cask foo`), all of them are reported and nothing is
#     written; rerun with a REGEX that matches only the command you want.
#   - Output is `<last-token>.sh` with any tap prefix dropped
#     (dmno-dev/tap/varlock -> varlock.sh).
#   - A script is rewritten only if it is missing or is a single command equal
#     to the generated one. Comments, conditionals, or extra commands mark a
#     script hand-maintained, and it is skipped.
#   - Progress goes to stderr: one line per unique command, with repeats shown
#     as `(xN)` and, when the first occurrence had wrappers, the original line
#     as `from:`; then one line per conflicting script name; the exit status is
#     0 unless awk itself fails.

function logging(msg) {
    if (dry_run) {
        print "[DRY_RUN]: " msg > "/dev/stderr"
    } else {
        print msg > "/dev/stderr"
    }
}

# Report whether outputFile may be (re)written. A generated script has at most
# one command line; anything with comments, conditionals, or extra commands is
# hand-maintained and must not be clobbered.
function is_generated(path, expected,    line, commands, only) {
    commands = 0
    only = ""
    while ((getline line < path) > 0) {
        if (line == "" || line ~ /^#!/ || line ~ /^set -euo pipefail$/)
            continue
        if (line ~ /^#/) {
            close(path)
            return 0
        }
        commands++
        only = line
    }
    close(path)

    if (commands == 0)
        return 1
    return commands == 1 && only == expected
}

# Report the script name for a command: its last token, minus any tap prefix
# (e.g. dmno-dev/tap/varlock -> varlock).
function target_name(cmd,    n, fields, name) {
    n = split(cmd, fields)
    name = fields[n]
    sub(/.*\//, "", name)
    return name
}

# Report whether a word is a wrapper that can precede the real command.
function is_prefix(word) {
    return word == "sudo" || word == "command" || word == "env" ||
        word ~ /^[A-Za-z_][A-Za-z0-9_]*=/
}

# Drop leading wrappers and assignments so the script body is the bare install
# command. Unknown wrappers stay in place and are rejected by the caller.
function strip_prefix(cmd,    n, fields, i, j, out) {
    n = split(cmd, fields)
    i = 1
    while (i <= n && is_prefix(fields[i]))
        i++
    if (i > n)
        return cmd
    out = fields[i]
    for (j = i + 1; j <= n; j++)
        out = out " " fields[j]
    return out
}

BEGIN {
    # Only the literal "0" writes; an absent or empty dry_run reports.
    dry_run = (dry_run == "0") ? 0 : 1
    pick = (pick == 0 || !length(pick)) ? -1 : pick
}

/brew install/ {
    # Remove the command number/timestamp and clean up leading space
    $1=""
    $1=$1
    gsub(/^ +/,"")

    # Handle the "--cask" flag if it's at the end
    swap=$(NF-1)
    last=$NF
    if (last == "--cask") {
        $(NF-1)=last
        $NF=swap
    }

    # Keep the command before wrappers are stripped, for pick and the report.
    raw = $0

    # Drop `sudo`/`env`/`command` wrappers and leading assignments, so the
    # script body is the bare install command.
    $0 = strip_prefix($0)

    if (pick != -1 && raw !~ pick) {
        next
    }

    # A seeded script runs unattended, so a later sudo cannot prompt.
    if ($0 ~ /(^|[;&|])[[:space:]]*sudo[[:space:]]/) {
        logging("skip sudo in command: " raw)
        next
    }

    # Only real installs: `history | grep brew install` and typos like
    # `home brew install foo` merely contain the phrase.
    if ($0 !~ /^brew install /) {
        logging("skip not an install: " raw)
        next
    }

    # Remember first-seen order so the report reads like the history file.
    if (!($0 in seen)) {
        order[++nunique] = $0
        firstraw[$0] = raw
    }
    seen[$0]++
}

END {
    # Group commands by script name, keeping first-seen order for the report.
    for (i = 1; i <= nunique; i++) {
        cmd = order[i]
        detail = seen[cmd] > 1 ? "x" seen[cmd] : ""
        if (firstraw[cmd] != cmd)
            detail = detail (detail == "" ? "" : ", ") "from: " firstraw[cmd]
        logging("found line: " cmd (detail == "" ? "" : " (" detail ")"))
        name = target_name(cmd)
        if (!(name in ncmd))
            nameorder[++nnames] = name
        ncmd[name]++
        candidate[name, ncmd[name]] = cmd
    }

    for (j = 1; j <= nnames; j++) {
        name = nameorder[j]
        outputFile = name ".sh"

        # Two different commands can claim one script name (brew install foo
        # vs brew install --cask foo). Report every candidate, write none.
        if (ncmd[name] > 1) {
            clash = candidate[name, 1]
            for (k = 2; k <= ncmd[name]; k++)
                clash = clash " | " candidate[name, k]
            logging("conflict for " outputFile ": " clash)
            logging("conflict for " outputFile ": nothing written; rerun with a REGEX that matches only one of them")
            continue
        }

        cmd = candidate[name, 1]

        if (!is_generated(outputFile, cmd)) {
            logging("skip hand-maintained: " outputFile)
            continue
        }

        logging("writing install-script: " outputFile)

        # Write command to its own shell script
        if (!dry_run) {
            print "#!/usr/bin/env bash\n\nset -euo pipefail\n\n" cmd > outputFile
            close(outputFile)
        }
    }
}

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
#   Feed bare `brew install` lines; chained commands are copied verbatim and
#   named after their last token.
#
# Options (-v assignments)
#   -v pick=REGEX   awk regex matched against the command; empty or 0 = all.
#   -v dry_run=N    0 writes files; absent or any other value only reports.
#
# Behaviour
#   - Lines from the `history` command itself (`history | grep brew install`)
#     are skipped, so only real installs are seeded.
#   - A trailing `--cask` is moved in front of its argument.
#   - Each command is written once, even if it appears repeatedly.
#   - Output is `<last-token>.sh` with any tap prefix dropped
#     (dmno-dev/tap/varlock -> varlock.sh).
#   - A script is rewritten only if it is missing or is a single command equal
#     to the generated one. Comments, conditionals, or extra commands mark a
#     script hand-maintained, and it is skipped.
#   - Progress goes to stderr; the exit status is 0 unless awk itself fails.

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

BEGIN {
    dry_run = (dry_run == 0) ? 0 : 1
    pick = (pick == 0 || !length(pick)) ? -1 : pick
}

# `history | grep brew install` lines match /brew install/ too; skip them.
/brew install/ && !/history/ {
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

    if (pick != -1 && $0 !~ pick) {
        next
    }

    logging("found line: " $0)

    # Keep one entry per command; a history file often repeats installs.
    pending[$0]++
}

END {
    for (cmd in pending) {
        # Get the last field to use as filename, stripping any tap prefix
        # (e.g. dmno-dev/tap/varlock -> varlock.sh).
        n = split(cmd, fields)
        name = fields[n]
        sub(/.*\//, "", name)
        outputFile = name ".sh"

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

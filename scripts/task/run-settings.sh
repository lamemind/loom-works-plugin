#!/usr/bin/env bash

# Usage: run-settings.sh [<project root>]      (default: $PWD)
#
# The entry of run_settings.py for the skills: it finds Python and passes the argument. The printed lines and the exit
# code are the ones of the module; without Python 3, exit 1.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# On Windows `python3` can be the alias of the Microsoft Store, which exists and does not answer: the name is not
# enough, the interpreter is tried.
for candidate in python3 python; do
    if "$candidate" -c 'import sys; sys.exit(sys.version_info[0] != 3)' </dev/null >/dev/null 2>&1; then
        exec "$candidate" -B -I "${SCRIPT_DIR}/run_settings.py" "${1:-$PWD}"
    fi
done

echo "ERROR: without Python 3 the settings of the runs cannot be read" >&2
exit 1

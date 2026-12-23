"""
run_settings — the model and the effort in force for the runs of a Run Plan, one line per activity:

  RUN_ACTIVITY|run-judgment|claude-opus-5-6|high

The preflight writes these values in the Run Plan. Each value comes from the first level that has it: the override of the
project for the action `run`, the choice of the user, the default of the plugin. Files and precedence are in
docs/activity-models.md. A value that is not valid is skipped with a warning on stderr.

Usage: run_settings.py <project root>. Exit: 0 · 1 the declaration of the plugin cannot be read.
"""

import json
import os
import re
import sys

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DECLARATION_PATH = os.path.join(PLUGIN_ROOT, "loom-activities.json")
USER_FILE = os.path.join(os.path.expanduser("~"), ".claude", "loom-works", "loom-works-user.json")
RUN_PREFIX = "run-"
VALUE_PATTERNS = {
    "model": re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@\[\]-]*"),
    "effort": re.compile(r"low|medium|high|xhigh|max"),
}


def print_warning(warning_text):
    print(f"warning: {warning_text}", file=sys.stderr)


def read_values(file_path, *keys):
    """The object under the keys of a JSON file; an empty one when the file or a key is missing."""
    try:
        with open(file_path, encoding="utf-8") as json_file:
            found = json.load(json_file)
        for key in keys:
            found = found.get(key, {})
        return dict(found)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, TypeError, AttributeError) as error:
        print_warning(f"{file_path} is ignored: {error}")
        return {}


def valid_value(field_name, *sources):
    """The first valid value among `(name of the source, its values)`; an empty text when none has one."""
    for source_name, source_values in sources:
        value = source_values.get(field_name)
        if value is None:
            continue
        if isinstance(value, str) and VALUE_PATTERNS[field_name].fullmatch(value):
            return value
        print_warning(f"{source_name}: {field_name} is ignored: {value!r}")
    return ""


def main():
    if len(sys.argv) != 2:
        print("usage: run_settings.py <project root>", file=sys.stderr)
        return 1
    project_file = os.path.join(sys.argv[1], ".claude", "loom-works.json")
    try:
        with open(DECLARATION_PATH, encoding="utf-8") as declaration_file:
            declaration = json.load(declaration_file)
    except (OSError, ValueError) as error:
        print(f"ERROR: {DECLARATION_PATH}: {error}", file=sys.stderr)
        return 1
    project_values = read_values(project_file, "spawn", "run")
    for activity in declaration["activities"]:
        if not activity["id"].startswith(RUN_PREFIX):
            continue
        sources = [
            (project_file, project_values),
            (USER_FILE, read_values(USER_FILE, "activities", declaration["component"], activity["id"])),
            (DECLARATION_PATH, activity),
        ]
        print("|".join(["RUN_ACTIVITY", activity["id"], *(valid_value(name, *sources) for name in VALUE_PATTERNS)]))
    return 0


sys.exit(main())

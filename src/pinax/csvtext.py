# SPDX-License-Identifier: Apache-2.0
"""CSV that is safe to open in a spreadsheet. Excel and others run a cell that starts with one of a few characters as
a formula, and some cells hold what anyone can choose: a file's extension, an account's name, the username of a failed
sign-in. Those get an apostrophe in front, which a spreadsheet takes as "this is text"; numbers are left as they are.
A page's own downloads do the same (`csvCell` in js/core.js)."""

import csv
import re

RISKY = r"^[=+\-@\t\r]"
NUMBER = r"^[-+]?[0-9]+(\.[0-9]+)?$"


def cell(value):
    if isinstance(value, str) and re.match(RISKY, value) and not re.match(NUMBER, value):
        return "'" + value
    return value


def cell_sql(column: str) -> str:
    """`cell`, as SQL for DuckDB."""
    return (f"CASE WHEN regexp_matches({column}, '{RISKY}') AND NOT regexp_matches({column}, '{NUMBER}') "
            f"THEN '''' || {column} ELSE {column} END")


class Writer:
    """csv.writer, with each value as `cell` gives it."""

    def __init__(self, out):
        self._out = csv.writer(out)

    def writerow(self, row) -> None:
        self._out.writerow([cell(v) for v in row])

    def writerows(self, rows) -> None:
        for row in rows:
            self.writerow(row)

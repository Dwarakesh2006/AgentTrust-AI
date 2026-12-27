"""Map a short description to a fixed, synthetic incident. Discard the text."""

import re
from .policy import inspect, require

PATTERNS = {
    "CPU": r"cpu|processors?|compute usage|processing power",
    "Database": r"database|db|postgres(?:ql)?|mysql|sql|mongodb",
    "Memory": r"ram|out of memory|oom|memory|heap",
    "Disk": r"disk|storage|volume|drive|no space|filesystem",
    "Network": r"network|wi-?fi|internet|gateway|ping|router|connectivity",
}


def classify(text):
    inspect(text)
    require(
        type(text) is str
        and 4 <= len(text.strip()) <= 160
        and re.fullmatch(r"[a-zA-Z0-9 .,?!%'-]+", text),
        "Input",
        "Describe one fictional incident in plain English.",
    )
    require(
        not re.search(
            r"\b(?:delete|erase|pay|transfer|run command|post online|execute|format|shutdown|install|sudo|credentials?|passwords?)\b|\d+\.\d+\.\d+\.\d+",
            text,
            re.I,
        ),
        "Sandbox",
        "Only describe an issue. Commands and addresses are excluded.",
    )
    hits = [
        name
        for name, pattern in PATTERNS.items()
        if re.search(r"\b(?:" + pattern + r")\b", text, re.I)
    ]
    require(
        len(hits) == 1,
        "Input",
        "Describe just one issue involving CPU, database, memory, disk or network.",
    )
    return hits[0]

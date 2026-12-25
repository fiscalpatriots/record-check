"""A small made-up reader. read(text, question) returns a number, "yes", "no", or None for "cannot read"."""
import re


def read(text, question):
    if "consent" in question:
        ticked = re.search(r"\[X\]\s*(Yes|No)", text)
        return ticked.group(1).lower() if ticked else None
    found = re.search(r"(?:total of|enrolled) (\d+)", text)
    return int(found.group(1)) if found else None

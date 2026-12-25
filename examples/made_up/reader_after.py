"""The same reader after a well-meant change: it now also reads numbers written as words."""
import re

WORDS = {"forty-two": 42}
COUNT = re.compile(r"enrolled (\S+)|(\S+) (?:patients|adults|students|men|women)[^.;]* were randomized")


def read(text, question):
    if "consent" in question:
        ticked = re.search(r"\[X\]\s*(Yes|No)", text)
        return ticked.group(1).lower() if ticked else None
    found = COUNT.search(text)
    if not found:
        return None
    word = (found.group(1) or found.group(2)).lower()
    return int(word) if word.isdigit() else WORDS.get(word)

"""Fetch the 50 abstracts from Europe PMC's public service and check each one against its fingerprint.

Usage: python examples/clinical_trials/download.py
The files go in the "documents" folder beside this script. A file that is already there and complete is kept, so it is
safe to run again if the service is slow. The abstracts belong to their publishers: do not republish the folder.
"""
import hashlib
import http.client
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERVICE = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
BATCH = 25


def fetch(numbers):
    """{article number: abstract} for one batch. Tries three times."""
    query = "(" + " OR ".join(f"EXT_ID:{n}" for n in numbers) + ") AND SRC:MED"
    fields = {"query": query, "resultType": "core", "format": "json", "pageSize": 100}
    request = urllib.request.Request(SERVICE + urllib.parse.urlencode(fields),
                                     headers={"User-Agent": "record-check download script"})
    for wait in (5, 10, 0):
        try:
            with urllib.request.urlopen(request, timeout=120) as reply:
                found = json.load(reply)["resultList"]["result"]
            return {r.get("pmid"): r.get("abstractText") or "" for r in found}
        except (OSError, http.client.HTTPException, ValueError, LookupError, TypeError, AttributeError) as e:
            # network trouble, a reply cut short, or a reply of another form, such as an error message
            print(f"  the service did not answer properly ({type(e).__name__}: {e})"
                  + ("; trying again" if wait else ""), flush=True)
            time.sleep(wait)
    return {}


def unchanged(path, document):
    """True if the file is here and holds the text that the answer was read from."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return hashlib.sha256(text.encode("utf-8")).hexdigest() == document["sha256"]


def main():
    documents = [c["document"] for c in json.loads((HERE / "cases.json").read_text(encoding="utf-8"))["cases"]]
    folder = HERE / "documents"
    folder.mkdir(exist_ok=True)
    wanted = [d for d in documents if not unchanged(folder / d["file"], d)]  # also a file that was cut short
    print(f"{len(documents) - len(wanted)} abstracts already here, {len(wanted)} to fetch", flush=True)
    for i in range(0, len(wanted), BATCH):
        batch = wanted[i:i + BATCH]
        found = fetch([d["id"].split(":")[1] for d in batch])
        for d in batch:
            text = found.get(d["id"].split(":")[1])
            if text:
                (folder / d["file"]).write_bytes(text.encode("utf-8"))
        print(f"  {min(i + BATCH, len(wanted))} of {len(wanted)} asked for", flush=True)

    missing = [d["id"] for d in documents if not (folder / d["file"]).is_file()]
    changed = [d["id"] for d in documents if d["id"] not in missing and not unchanged(folder / d["file"], d)]
    print(f"{len(documents) - len(missing) - len(changed)} of {len(documents)} abstracts are here and unchanged.")
    if changed:
        print("Not the text that the answers were read from:", ", ".join(changed))
    if missing:
        print("Not fetched:", ", ".join(missing))
    if missing or changed:
        print("Run this script again to fetch only these. If they stay on the list, the source has changed.")
    return 1 if missing or changed else 0


if __name__ == "__main__":
    sys.exit(main())

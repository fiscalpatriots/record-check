"""Runs the original rule and all 24 rewrites on the 50 abstracts again, and compares every answer with the saved ones.

Usage, from the top folder of the repository:
    python examples/clinical_trials/download.py
    python examples/rewrite_pilot/rerun.py
This runs code that AI models wrote. guard_rev1.py refuses modules and names that reach files, the network or other
programs, and blocks such actions while the code runs. That is a precaution, not a sealed box.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRIALS = HERE.parent / "clinical_trials"


def answers(module, texts):
    try:
        done = subprocess.run([sys.executable, "-I", str(HERE / "run_one_rev1.py"), "answers", str(module)],
                              input=json.dumps(texts).encode("utf-8"), capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        return None, "time limit"
    out = done.stdout.decode("utf-8", "replace")
    if "RESULT" not in out:
        return None, "the program died"
    result = json.loads(out.split("RESULT")[1])
    return result["answers"], result["error"]


def main():
    cases = json.loads((TRIALS / "cases.json").read_text(encoding="utf-8"))["cases"]
    paths = [TRIALS / "documents" / c["document"]["file"] for c in cases]
    if not all(p.is_file() for p in paths):
        print("The abstracts are not here. Run this first: python examples/clinical_trials/download.py")
        return 2
    texts = [p.read_bytes().decode("utf-8") for p in paths]
    saved = json.loads((HERE / "results" / "answers-rev1.json").read_text(encoding="utf-8"))["answers"]
    modules = {"version-1": HERE / "author-input" / "enrol_rule.py"}
    modules.update({d.name: d / "enrol_rule.py" for d in sorted((HERE / "rewrites").iterdir()) if d.is_dir()})
    same = different = stopped = 0
    for name, module in modules.items():
        now, error = answers(module, texts)
        if now is None and name not in saved:
            stopped += 1
            print(f"{name:<22}stopped with an error, as in the pilot: {error}")
        elif now == saved.get(name):
            same += 1
            print(f"{name:<22}all {len(now)} answers as saved")
        else:
            different += 1
            print(f"{name:<22}DIFFERENT from the saved answers {error or ''}")
    print(f"{same} as saved, {stopped} stopped with an error, {different} different.")
    return 1 if different else 0


if __name__ == "__main__":
    sys.exit(main())

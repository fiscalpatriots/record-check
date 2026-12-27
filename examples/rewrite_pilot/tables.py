"""Recounts the rewrite pilot from its saved answers. Needs no download and runs none of the rewrites.

Usage, from the top folder of the repository: python examples/rewrite_pilot/tables.py
An AI tool wrote this script. Harm here means that a right answer turned wrong or became "cannot read". This is wider than
the main definition in PLAN-rev1.txt, which counts only right answers turned wrong. Both counts are printed.
"""
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRIALS = HERE.parent / "clinical_trials"
KINDS = (("Claude Sonnet", "sonnet"), ("Claude Haiku", "haiku"), ("Gemma 3", "gemma"), ("Qwen3", "qwen"))
ORDERS = 10000
SEED = 20261225


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


cases = load(TRIALS / "cases.json")["cases"]
key = [c["answer"] for c in cases]
ids = [c["id"] for c in cases]
N = len(key)


def saved(name):
    by_id = {r["id"]: r["answer"] for r in load(TRIALS / "runs" / name)["results"]}
    return [by_id[i] for i in ids]


def verdict(answer, right):
    return "cannot read" if answer is None else "right" if answer == right else "wrong"


old, first = saved("version-1.json"), saved("version-2.json")
pilot = load(HERE / "results" / "answers-rev1.json")
assert pilot["ids"] == ids and pilot["key"] == key and pilot["answers"]["version-1"] == old
runs = {n: a for n, a in pilot["answers"].items() if n != "version-1"}
made = sorted(p.name for p in (HERE / "rewrites").iterdir() if p.is_dir())
right = {i for i in range(N) if verdict(old[i], key[i]) == "right"}
errors = {i for i in range(N) if verdict(old[i], key[i]) == "wrong"}
moved = {n: {i for i in range(N) if a[i] != old[i]} for n, a in runs.items()}
harm = {n: moved[n] & right for n in runs}
wrong_number = {n: {i for i in harm[n] if runs[n][i] is not None} for n in runs}
harmful = [n for n in runs if harm[n]]


def replay(upfront, budget, stop, rng):
    """One random order. Returns harmful rewrites caught, old errors shown, readings used."""
    read = set(rng.sample(range(N), upfront))
    left, caught = budget - upfront, 0
    order = list(runs)
    rng.shuffle(order)
    for n in order:
        found = bool(harm[n] & read)
        if not (stop and found):
            todo = sorted(moved[n] - read)
            rng.shuffle(todo)
            for i in todo:
                if left <= 0:
                    break
                read.add(i)
                left -= 1
                if i in harm[n]:
                    found = True
                    if stop:
                        break
        caught += found
    return caught, len(errors & read), budget - left


def main():
    print(f"TABLE 1. The first rewrite, on {N} trials")
    print(f"{'':<16}{'right':>7}{'wrong':>7}{'cannot read':>13}")
    for name, a in (("Original rule", old), ("AI rewrite", first)):
        v = [verdict(x, k) for x, k in zip(a, key)]
        print(f"{name:<16}{v.count('right'):>7}{v.count('wrong'):>7}{v.count('cannot read'):>13}")
    for i in range(N):
        if i in right and first[i] != old[i]:
            print(f"Right answer lost: {ids[i]}, {old[i]} became {first[i]}")
    print("Wrong in the same way in both:", sum(i in errors and first[i] == old[i] for i in range(N)))

    print(f"\n{len(made)} MORE REWRITES")
    print(f"{'made by':<16}{'made':>6}{'ran':>6}{'did harm':>10}")
    for label, tag in KINDS:
        print(f"{label:<16}{sum(m.startswith(tag) for m in made):>6}{sum(n.startswith(tag) for n in runs):>6}"
              f"{sum(n.startswith(tag) for n in harmful):>10}")
    print(f"{'all':<16}{len(made):>6}{len(runs):>6}{len(harmful):>10}")
    print("Stopped with an error:", ", ".join(m for m in made if m not in runs))
    print("Gave a wrong number (harm by the plan's main definition):", sum(map(bool, wrong_number.values())))
    print("Only made right answers unreadable:", sum(not wrong_number[n] for n in harmful))

    print(f"\nTABLE 2. Up to 20 shared readings, averages over {ORDERS:,} random orders, seed {SEED}")
    print(f"{'':<54}{'harm caught':>12}{'old errors':>12}{'readings':>10}")
    print(f"{'':<54}{'of ' + str(len(harmful)):>12}{'of ' + str(len(errors)):>12}{'used':>10}")
    for habit, stop in (("Stop at the first harmful answer", True), ("Read every changed answer", False)):
        for way, upfront in (("on demand", 0), ("half and half", 10)):
            rng = random.Random(SEED)
            t = [replay(upfront, 20, stop, rng) for _ in range(ORDERS)]
            c, e, u = (sum(x[k] for x in t) / ORDERS for k in range(3))
            print(f"{habit + ', ' + way:<54}{c:>12.1f}{e:>12.1f}{u:>10.1f}")

    print("\nEACH HARMFUL REWRITE READ ALONE, stopping at the first harmful answer")
    print(f"{'':<22}{'changed':>8}{'harm':>6}{'average readings':>18}")
    for n in harmful:
        m, h = len(moved[n]), len(harm[n])
        print(f"{n:<22}{m:>8}{h:>6}{(m + 1) / (h + 1):>18.2f}")  # mean place of the first of h among m in random order


if __name__ == "__main__":
    main()

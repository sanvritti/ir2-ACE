"""Pick the adaptation checkpoint with the best dev-set TGC and freeze it (the paper-style "select on validation, then test").

  python -m replication.appworld.select_playbook --root ROOT --prefix aw_gt_s0_dev --checkpoints NAME=PATH ... --out FROZEN.txt

Each NAME=PATH was evaluated on dev as experiment <prefix>_<NAME>; the result is read from official_dev.json. The checkpoints are
given in training order; a later one replaces the current best only if its TGC is strictly higher (the rule upstream ACE uses for
its own best-playbook tracking, so ties keep the earlier, smaller playbook). The choice and all scores go to <out>.json.
"""
import argparse
import json
import shutil
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", required=True)
    p.add_argument("--prefix", required=True)
    p.add_argument("--checkpoints", nargs="+", required=True, help="NAME=PATH in training order")
    p.add_argument("--out", required=True)
    args = p.parse_args()

    scores, best = [], None
    for item in args.checkpoints:
        name, path = item.split("=", 1)
        result_file = Path(args.root) / "experiments" / "outputs" / f"{args.prefix}_{name}" / "run" / "official_dev.json"
        if not result_file.exists() or not Path(path).exists():
            scores.append({"checkpoint": name, "path": path, "tgc": None, "sgc": None, "note": "missing"})
            continue
        r = json.loads(result_file.read_text())
        scores.append({"checkpoint": name, "path": path, "tgc": r["tgc"], "sgc": r["sgc"]})
        if best is None or r["tgc"] > best["tgc"]:
            best = scores[-1]
    if best is None:
        raise SystemExit("no checkpoint has a dev result")
    shutil.copy(best["path"], args.out)
    Path(args.out + ".json").write_text(json.dumps({"selected": best["checkpoint"], "rule": "highest dev TGC, ties keep earlier",
                                                    "scores": scores}, indent=2))
    print(json.dumps({"selected": best["checkpoint"], "scores": scores}))


if __name__ == "__main__":
    main()

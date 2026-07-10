"""data/seed + data/contributed → gt.jsonl (score_greatnumber.py --gt-jsonl 입력).
사용: python harness/build_gt_jsonl.py > gt.jsonl
"""
import glob, json, os, sys

for d in sorted(glob.glob("data/seed/*/") + glob.glob("data/contributed/*/")):
    gt_p = os.path.join(d, "gt.md")
    meta_p = os.path.join(d, "meta.json")
    if not os.path.exists(gt_p):
        continue
    meta = json.load(open(meta_p)) if os.path.exists(meta_p) else {}
    cats = meta.get("categories") or ["all"]
    sys.stdout.write(json.dumps({
        "id": os.path.basename(d.rstrip("/")),
        "text": open(gt_p, errors="ignore").read(),
        "gnb_cat": cats[0],
    }, ensure_ascii=False) + "\n")

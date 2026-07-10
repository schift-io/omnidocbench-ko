"""Great Number Bench (GNB) — 숫자 무결성 채점기.

"틀리면 안 되는 숫자"(회계·마케팅 지표·실험 수치·전화번호·사업자번호)를 CER과 별도 축으로 측정.
CER 1%는 숫자 한 자리 오류(₩1,234,567→₩1,234,467)를 못 잡는다 — 여기선 숫자 entity 단위 exact match.

입력: OmniDocBench GT json(트랙별) + preds 디렉토리({track}.jsonl, {"image","doclang"}).
출력: 트랙×카테고리 NEM(Number Exact Match) + miss/hallucination + 오류 유형 분류.

  python score_greatnumber.py --preds preds/v5_ck70000 [--tracks general,printed,slide,oldscan]
  python score_greatnumber.py --gt-jsonl gnb_v1.jsonl --pred-jsonl preds_gnb.jsonl   # KT 마이닝셋용

카테고리: phone(전화) biznum(사업자) date currency(콤마그룹/통화) decimal(소수·%) integer
매칭: (category,canon) multiset exact → 잔여는 같은 카테고리 내 최소 편집거리 짝(오류 분류용)
  → GT 잔여=missed, pred 잔여=hallucinated.
오류 분류: digit substitution(자릿수 유지 치환), magnitude(자리 추가/누락=자릿수 변화), decimal(소수점 이동/유실).

GNS(Great Number Score) = (exact·W_EXACT + substitution·W_SUB + (magnitude+decimal)·W_MAG
                           + missed·W_MISS + halluc·W_HALLUC) / n_gt
  W: exact +1 / substitution −1(자릿값만 틀림, 저위험) / magnitude·decimal −3(자릿수·소수점 이동,
     보통 10^n배 값 오차 — 편집거리는 같아도 회계적 위험은 치환보다 훨씬 큼) / missed −1 / halluc −5(없는 숫자 창조).
  범위 [−1.0, +1.0] (바닥 −1 = 완전 실패). hallucination이 지배 페널티 — "빈칸에 숫자 지어내는" 엔진은 음수로 떨어진다.
  (2026-07-10 severity-weighted 개정: 이전엔 corrupt 전체를 −2로 균일 처벌 — 82,000,000→8,200,000처럼
  0 하나 빠져 10배 값이 뒤집히는 오류와 1,234,567→1,234,467 같은 끝자리 오독이 같은 벌점을 받는 결함이 있었음.
  classify()가 이미 계산하던 substitution/magnitude/decimal 분류를 벌점에 반영.)
"""
import argparse, collections, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, "_artifacts")
ODB_GT = {
    "general": f"{ART}/general/gt/OmniDocBench_ko.json",
    "printed": f"{ART}/printed/gt/OmniDocBench_ko.json",
    "slide":   f"{ART}/slide/gt/OmniDocBench_ko.json",
    "oldscan": f"{ART}/dclg_ko/gt/OmniDocBench_ko.json",
}

_TAG = re.compile(r"<[^>]*>")

# 우선순위 순서(먼저 매칭된 span이 이김). canon = 자리수·소수점만 남긴 정규형.
_PATTERNS = [
    ("phone",    re.compile(r"(?<!\d)(?:\+82[-\s]?)?0\d{1,2}[-.)\s]\d{3,4}[-\s]\d{4}(?!\d)")),
    ("biznum",   re.compile(r"(?<!\d)\d{3}-\d{2}-\d{5}(?!\d)")),
    ("date",     re.compile(r"(?<!\d)\d{4}\s?[.\-/년]\s?\d{1,2}\s?[.\-/월]\s?\d{1,2}\s?일?(?!\d)")),
    ("currency", re.compile(r"(?<![\d,.])[-△▲(]?\d{1,3}(?:,\d{3})+(?:\.\d+)?\)?(?![\d,])")),
    ("decimal",  re.compile(r"(?<![\d.,])-?\d+\.\d+\s?%?(?![\d.])")),
    ("integer",  re.compile(r"(?<![\d.,-])\d+(?![\d.,])")),
]
_NEG = ("(", "△", "▲", "-")


def canon(cat, raw):
    sign = "-" if (cat == "currency" and raw.lstrip()[:1] in _NEG) or raw.startswith("-") else ""
    if cat in ("phone", "biznum", "date"):
        return "".join(c for c in raw if c.isdigit())
    body = "".join(c for c in raw if c.isdigit() or c == ".").strip(".")
    return sign + body


def extract(text):
    """dclg/plain 텍스트 → [(cat, canon, raw)]. 태그는 공백으로 치환(셀 경계 붙음 방지)."""
    t = _TAG.sub(" ", text)
    taken = []  # (start,end)
    out = []
    for cat, pat in _PATTERNS:
        for m in pat.finditer(t):
            s, e = m.span()
            if any(s < te and e > ts for ts, te in taken):
                continue
            taken.append((s, e))
            c = canon(cat, m.group())
            if cat == "integer" and len(c) <= 1:
                continue  # 한 자리 단독 정수는 노이즈(목차 번호 등) — 제외
            out.append((cat, c, m.group().strip()))
    return out


# ── dclg 구조 기반 파싱(우리 모델/GT 전용): 표 셀 단위 numeric-cell 추출 ──
_TABLE = re.compile(r"<table\b.*?</table>", re.S)
_CELL = re.compile(r"<(?:fcel|ecel|ched|rhed|lcel|ucel|xcel)\b[^>]*>")
_LOC = re.compile(r"<location[^>]*/?>")


def extract_cells(dclg):
    """dclg 표에서 셀 텍스트 리스트. 숫자 우세 셀만 canon으로 반환 [(canon, raw)]."""
    out = []
    for tm in _TABLE.finditer(dclg):
        body = _LOC.sub(" ", tm.group())
        parts = _CELL.split(body)
        for p in parts[1:]:  # 첫 조각은 <table> 헤더부
            cell = _TAG.sub(" ", p).strip()
            if not cell:
                continue
            digits = sum(c.isdigit() for c in cell)
            if digits >= 1 and digits / max(len(cell.replace(" ", "")), 1) > 0.5:
                c = "".join(ch for ch in cell if ch.isdigit() or ch == ".").strip(".")
                if c and any(ch.isdigit() for ch in c):
                    sign = "-" if cell.lstrip()[:1] in _NEG else ""
                    out.append((sign + c, cell))
    return out


def score_cells(gt_dclg, pred_dclg):
    """양쪽 다 dclg일 때 표 numeric cell 단위 exact match."""
    g = extract_cells(gt_dclg)
    p = extract_cells(pred_dclg)
    gc = collections.Counter(c for c, _ in g)
    pc = collections.Counter(c for c, _ in p)
    ex = sum((gc & pc).values())
    return {"cell_gt": len(g), "cell_pred": len(p), "cell_exact": ex}


def _lev(a, b):
    if a == b:
        return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def classify(g, p):
    """corrupted 쌍 오류 유형: decimal(소수점 위치/유무) / magnitude(자릿수 변화) / substitution."""
    gd, pd = g.replace(".", "").replace("-", ""), p.replace(".", "").replace("-", "")
    if gd == pd:
        return "decimal"
    if len(gd) != len(pd):
        return "magnitude"
    return "substitution"


def score_doc(gt_text, pred_text):
    gt = extract(gt_text)
    pr = extract(pred_text)
    gt_left = collections.Counter((c, v) for c, v, _ in gt)
    pr_left = collections.Counter((c, v) for c, v, _ in pr)
    exact = gt_left & pr_left
    gt_left -= exact
    pr_left -= exact
    # 잔여: 같은 카테고리 내 최소편집거리 greedy 짝 (분류용)
    pairs, subs = [], collections.Counter()
    gl = sorted(gt_left.elements())
    pl = sorted(pr_left.elements())
    used = set()
    for gc, gv in gl:
        best, bi = None, None
        for i, (pc, pv) in enumerate(pl):
            if i in used or pc != gc:
                continue
            d = _lev(gv, pv)
            if d <= max(2, int(len(gv) * 0.4)) and (best is None or d < best):
                best, bi = d, i
        if bi is not None:
            used.add(bi)
            pairs.append((gv, pl[bi][1]))
    matched_corrupt = len(pairs)
    kinds = collections.Counter(classify(g, p) for g, p in pairs)
    for g, p in pairs:  # 자릿수 유지 치환의 digit confusion
        if len(g) == len(p):
            subs.update((a, b) for a, b in zip(g, p) if a != b and a.isdigit() and b.isdigit())
    n_gt, n_pr, n_exact = len(gt), len(pr), sum(exact.values())
    cat_gt = collections.Counter(c for c, _, _ in gt)
    cat_ex = collections.Counter()
    for (c, _), k in exact.items():
        cat_ex[c] += k
    return {
        "n_gt": n_gt, "n_pred": n_pr, "exact": n_exact,
        "corrupt": matched_corrupt,
        "missed": len(gl) - matched_corrupt,
        "halluc": n_pr - n_exact - matched_corrupt,
        "kinds": kinds, "subs": subs, "cat_gt": cat_gt, "cat_exact": cat_ex,
        "corrupt_pairs": pairs[:5],
    }


def _merge(agg, r):
    for k in ("n_gt", "n_pred", "exact", "corrupt", "missed", "halluc"):
        agg[k] += r[k]
    agg["kinds"].update(r["kinds"])
    agg["subs"].update(r["subs"])
    agg["cat_gt"].update(r["cat_gt"])
    agg["cat_exact"].update(r["cat_exact"])


def _new_agg():
    return {"n_gt": 0, "n_pred": 0, "exact": 0, "corrupt": 0, "missed": 0, "halluc": 0,
            "kinds": collections.Counter(), "subs": collections.Counter(),
            "cat_gt": collections.Counter(), "cat_exact": collections.Counter()}


W = {"exact": 1.0, "substitution": -1.0, "magnitude": -3.0, "decimal": -3.0,
     "missed": -1.0, "halluc": -5.0}


def _ser(agg):
    return {k: ({"→".join(map(str, kk)) if isinstance(kk, tuple) else kk: vv
                 for kk, vv in v.items()} if isinstance(v, collections.Counter) else v)
            for k, v in agg.items() if k != "corrupt_pairs"}


def gns(agg):
    g = agg["n_gt"] or 1
    k = agg.get("kinds") or {}
    raw = (agg["exact"] * W["exact"]
           + k.get("substitution", 0) * W["substitution"]
           + (k.get("magnitude", 0) + k.get("decimal", 0)) * W["magnitude"]
           + agg["missed"] * W["missed"] + agg["halluc"] * W["halluc"]) / g
    return max(raw, -1.0)  # 바닥 −1.0 (완전 실패). 환각 폭주 시 발산 방지


def load_preds(path):
    out = {}
    for l in open(path, errors="ignore"):
        if not l.strip():
            continue
        d = json.loads(l)
        iid = os.path.splitext(os.path.basename(d.get("image") or d.get("id") or ""))[0]
        out[iid] = d.get("doclang") or d.get("pred_raw") or d.get("text") or d.get("pred") or ""
    return out


def gt_text_odb(entry):
    dets = [b for b in entry["layout_dets"] if not b.get("ignore") and b.get("text")]
    dets.sort(key=lambda b: (b.get("order") is None, b.get("order", 0)))
    return "\n".join(b["text"] for b in dets)


def report(name, agg, worst):
    g = agg["n_gt"] or 1
    nem = agg["exact"] / g
    print(f"\n== {name} ==  GT숫자 {agg['n_gt']}  NEM {nem:.4f}  GNS {gns(agg):+.4f}  "
          f"corrupt {agg['corrupt']/g:.4f}  missed {agg['missed']/g:.4f}  "
          f"halluc {agg['halluc']/max(agg['n_pred'],1):.4f}(of pred {agg['n_pred']})")
    k = agg["kinds"]
    if sum(k.values()):
        print(f"   오류유형: substitution {k['substitution']}  magnitude {k['magnitude']}  decimal {k['decimal']}")
    for cat in ("currency", "decimal", "integer", "phone", "biznum", "date"):
        cg = agg["cat_gt"].get(cat, 0)
        if cg:
            print(f"   {cat:9} {agg['cat_exact'].get(cat,0):5}/{cg:<5} NEM {agg['cat_exact'].get(cat,0)/cg:.4f}")
    if agg["subs"]:
        top = ", ".join(f"{a}→{b}×{n}" for (a, b), n in agg["subs"].most_common(8))
        print(f"   digit confusion: {top}")
    for iid, pairs in worst[:4]:
        print(f"   예) {iid}: " + "  ".join(f"{g}→{p}" for g, p in pairs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preds", help="preds 디렉토리 ({track}.jsonl)")
    ap.add_argument("--tracks", default="general,printed,slide,oldscan")
    ap.add_argument("--gt-jsonl", help="GNB 마이닝셋 GT jsonl ({id,text|doclang})")
    ap.add_argument("--pred-jsonl", help="GNB 마이닝셋 pred jsonl")
    ap.add_argument("--json-out")
    a = ap.parse_args()

    results = {}
    if a.gt_jsonl:  # GNB 마이닝셋 모드 — gnb_cat 그룹별 매트릭스
        rows = [json.loads(l) for l in open(a.gt_jsonl, errors="ignore") if l.strip()]
        prs = load_preds(a.pred_jsonl)
        groups = collections.defaultdict(lambda: (_new_agg(), []))
        total = _new_agg()
        cell_tot = collections.Counter()
        cell_by_cat = collections.defaultdict(collections.Counter)
        for row in rows:
            iid = row["id"]
            gtext = row.get("doclang") or row.get("text") or ""
            pred = prs.get(iid, "")
            r = score_doc(gtext, pred)
            cat = row.get("gnb_cat", "all")
            agg, worst = groups[cat]
            _merge(agg, r)
            _merge(total, r)
            if "<table" in gtext and "<doclang" in pred:  # dclg 기반 셀 파싱(우리 모델)
                cr = score_cells(gtext, pred)
                cell_tot.update(cr)
                cell_by_cat[cat].update(cr)
            if r["corrupt_pairs"]:
                worst.append((iid, r["corrupt_pairs"]))
        for cat in sorted(groups):
            agg, worst = groups[cat]
            worst.sort(key=lambda w: -len(w[1]))
            report(cat, agg, worst)
            cc = cell_by_cat.get(cat)
            if cc and cc.get("cell_gt"):
                print(f"   [dclg-cell] numeric cells {cc['cell_exact']}/{cc['cell_gt']} "
                      f"cellNEM {cc['cell_exact']/cc['cell_gt']:.4f} (pred {cc['cell_pred']})")
            results[cat] = _ser(agg)
            results[cat]["gns"] = gns(agg)
            if cc:
                results[cat]["cells"] = dict(cc)
        report("TOTAL", total, [])
        if cell_tot.get("cell_gt"):
            print(f"   [dclg-cell] numeric cells {cell_tot['cell_exact']}/{cell_tot['cell_gt']} "
                  f"cellNEM {cell_tot['cell_exact']/cell_tot['cell_gt']:.4f} (pred {cell_tot['cell_pred']})")
        results["TOTAL"] = _ser(total)
        results["TOTAL"]["gns"] = gns(total)
    else:
        total = _new_agg()
        for track in a.tracks.split(","):
            gp, pp = ODB_GT.get(track), os.path.join(a.preds, f"{track}.jsonl")
            if not (gp and os.path.exists(gp) and os.path.exists(pp)):
                print(f"skip {track}", file=sys.stderr)
                continue
            preds = load_preds(pp)
            agg, worst = _new_agg(), []
            for e in json.load(open(gp)):
                iid = os.path.splitext(os.path.basename(e["page_info"]["image_path"]))[0]
                r = score_doc(gt_text_odb(e), preds.get(iid, ""))
                _merge(agg, r)
                if r["corrupt_pairs"]:
                    worst.append((iid, r["corrupt_pairs"]))
            worst.sort(key=lambda w: -len(w[1]))
            report(track, agg, worst)
            _merge(total, agg)
            results[track] = _ser(agg)
            results[track]["gns"] = gns(agg)
        report("TOTAL", total, [])
        results["TOTAL"] = _ser(total)
    if a.json_out:
        json.dump(results, open(a.json_out, "w"), ensure_ascii=False)
        print("SAVED", a.json_out)


if __name__ == "__main__":
    main()

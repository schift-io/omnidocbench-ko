"""GNB 리더보드 뷰 — score_greatnumber.py --json-out 산출물들을 공식 5열 표로.
사용: python harness/leaderboard.py <라벨=score.json> [<라벨=score.json> ...]
  예: python harness/leaderboard.py clova=score_clova.json gemini=score_gemini.json

공식 표기 (GNS-v1 가중: exact +1 / 오독 −2 / 누락 −1 / 환각 −5):
  GNS = 헤드라인 총점 (신뢰). 4축 원시값(NEM·오독·누락·환각)을 반드시 병기 —
  가중에 이견이 있으면 원시값으로 재계산 가능해야 공식 벤치 자격이 있다.
"""
import json, sys

W = {"exact": 1.0, "substitution": -1.0, "magnitude": -3.0, "decimal": -3.0,
     "missed": -1.0, "halluc": -5.0}


def row(label, t):
    g = t["n_gt"] or 1
    gns = t.get("gns")
    if gns is None:
        k = t.get("kinds") or {}
        gns = max((t["exact"] * W["exact"]
                   + k.get("substitution", 0) * W["substitution"]
                   + (k.get("magnitude", 0) + k.get("decimal", 0)) * W["magnitude"]
                   + t["missed"] * W["missed"] + t["halluc"] * W["halluc"]) / g, -1.0)
    return (label, gns, t["exact"] / g, t["corrupt"] / g, t["missed"] / g,
            t["halluc"] / max(t["n_pred"], 1), t["n_gt"])


def main():
    rows = []
    for arg in sys.argv[1:]:
        label, _, path = arg.partition("=")
        if not path:
            label, path = arg, arg
        d = json.load(open(path))
        t = d.get("TOTAL") or d.get("gnb") or next(iter(d.values()))
        rows.append(row(label, t))
    rows.sort(key=lambda r: -r[1])
    print("| 엔진 | **GNS (총점)** | NEM | 오독 | 누락 | 환각 |")
    print("|---|---|---|---|---|---|")
    for label, gns, nem, cor, mis, hal, n in rows:
        print(f"| {label} | **{gns:+.3f}** | {nem:.3f} | {cor:.1%} | {mis:.1%} | {hal:.1%} |")
    print(f"\n(GT 숫자 {rows[0][6]:,}개 · GNS 가중 exact +1 / 치환 −1 / 자릿수·소수점이동 −3 / 누락 −1 / 환각 −5 · 범위 [−1,+1], 바닥 −1)")


if __name__ == "__main__":
    main()

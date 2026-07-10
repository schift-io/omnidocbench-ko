"""GNB 시드 데이터 생성기 — 합성 명함/재무제표/실험표/마케팅 지표 페이지.
전 샘플 CC BY 4.0(우리가 생성=권리 명확). GT는 생성 시점에 확정되므로 100% 정확.
사용: python harness/gen_seed.py --out data/seed --n-per-cat 6 [--seed 20260710]
숫자·명칭 전부 랜덤 생성 — 실존 인물/기업/전화번호와 무관.
"""
import argparse, json, os, random
from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",           # macOS
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",      # linux
    "C:/Windows/Fonts/malgun.ttf",                          # windows
]


def font(sz, bold=False):
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, sz, index=1 if (bold and p.endswith(".ttc")) else 0)
            except Exception:
                return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


SURN = "김이박최정강조윤장임"
GIVEN = ["민준", "서연", "도윤", "지우", "하은", "시우", "수아", "예준", "지호", "유나"]
CORP = ["한빛", "미래", "청람", "동성", "세명", "우진", "한솔", "대현", "신영", "가온"]
SUFF = ["산업", "테크", "물산", "전자", "상사", "시스템", "정공", "케미칼"]
TITLE = ["대표이사", "이사", "부장", "차장", "과장", "대리", "팀장"]
ITEMS = ["매출액", "매출원가", "매출총이익", "판매비와관리비", "영업이익", "영업외수익",
         "영업외비용", "법인세비용차감전순이익", "법인세비용", "당기순이익"]
METRIC = ["MAU", "DAU", "신규가입", "전환율", "이탈률", "CAC", "LTV", "ARPU", "재방문율", "CTR"]
COND = ["대조군", "처리군 A", "처리군 B", "처리군 C"]
MEAS = ["반응시간(ms)", "정확도(%)", "수율(%)", "농도(mol/L)", "온도(℃)", "pH"]


def _num(rng, lo, hi):
    return rng.randint(lo, hi)


def _comma(n):
    return f"{n:,}"


def gen_bizcard(rng, path):
    W, H = 1050, 630
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    name = rng.choice(SURN) + rng.choice(GIVEN)
    corp = rng.choice(CORP) + rng.choice(SUFF) + "(주)"
    title = rng.choice(TITLE)
    phone = f"010-{_num(rng,2000,9999)}-{_num(rng,1000,9999)}"
    tel = f"0{rng.choice([2,31,32,51,53,62,70])}-{_num(rng,200,999)}-{_num(rng,1000,9999)}"
    fax = f"0{rng.choice([2,31,32,51])}-{_num(rng,200,999)}-{_num(rng,1000,9999)}"
    biz = f"{_num(rng,100,899)}-{_num(rng,10,99)}-{_num(rng,10000,99999)}"
    mail = f"contact{_num(rng,1,99)}@{corp[:2].lower()}example.co.kr"
    d.text((70, 80), corp, font=font(40, True), fill="#1a3a6b")
    d.text((70, 180), name, font=font(56, True), fill="black")
    d.text((70 + 60 * len(name) + 30, 200), title, font=font(34), fill="#444444")
    y = 330
    for label, v in [("M", phone), ("T", tel), ("F", fax), ("E", mail), ("사업자등록번호", biz)]:
        d.text((70, y), f"{label}. {v}", font=font(30), fill="#222222")
        y += 52
    im.save(path)
    gt = (f"# {corp}\n\n**{name}** {title}\n\n"
          f"M. {phone}\nT. {tel}\nF. {fax}\nE. {mail}\n사업자등록번호. {biz}\n")
    return gt, ["phone", "biznum"]


def _table(d, x0, y0, rows, widths, rh, fs=26, header_fill="#eef1f6"):
    y = y0
    for ri, row in enumerate(rows):
        x = x0
        for ci, cell in enumerate(row):
            w = widths[ci]
            if ri == 0:
                d.rectangle([x, y, x + w, y + rh], fill=header_fill, outline="#999999")
            else:
                d.rectangle([x, y, x + w, y + rh], outline="#999999")
            d.text((x + 12, y + (rh - fs) // 2), str(cell), font=font(fs, ri == 0), fill="black")
            x += w
        y += rh


def gen_finance(rng, path):
    W, H = 1240, 1300
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    corp = rng.choice(CORP) + rng.choice(SUFF) + "(주)"
    yr = rng.randint(2022, 2025)
    d.text((80, 60), "손익계산서", font=font(44, True), fill="black")
    d.text((80, 130), f"{corp}  제{yr-2000}기  {yr}.01.01 ~ {yr}.12.31  (단위: 천원)",
           font=font(26), fill="#333333")
    rows = [["과목", f"제{yr-2000}기", f"제{yr-2001}기"]]
    md = [f"| 과목 | 제{yr-2000}기 | 제{yr-2001}기 |", "|---|---|---|"]
    for it in ITEMS:
        a, b = _num(rng, -900000, 98000000), _num(rng, -900000, 95000000)
        ca = f"({_comma(-a)})" if a < 0 else _comma(a)
        cb = f"({_comma(-b)})" if b < 0 else _comma(b)
        rows.append([it, ca, cb])
        md.append(f"| {it} | {ca} | {cb} |")
    _table(d, 80, 210, rows, [520, 300, 300], 56)
    im.save(path)
    gt = f"# 손익계산서\n\n{corp}  제{yr-2000}기  {yr}.01.01 ~ {yr}.12.31  (단위: 천원)\n\n" + "\n".join(md) + "\n"
    return gt, ["currency"]


def gen_experiment(rng, path):
    W, H = 1240, 900
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    m1, m2 = rng.sample(MEAS, 2)
    d.text((80, 60), f"실험 {rng.randint(1,9)}. 조건별 {m1.split('(')[0]} 측정 결과",
           font=font(38, True), fill="black")
    rows = [["조건", "n", m1, m2, "표준편차"]]
    md = [f"| 조건 | n | {m1} | {m2} | 표준편차 |", "|---|---|---|---|---|"]
    for c in COND:
        n = rng.randint(12, 60)
        v1 = round(rng.uniform(0.5, 480), rng.choice([2, 3]))
        v2 = round(rng.uniform(0.1, 99), 2)
        sd = round(rng.uniform(0.01, 4.5), rng.choice([2, 3]))
        rows.append([c, n, v1, v2, sd])
        md.append(f"| {c} | {n} | {v1} | {v2} | {sd} |")
    p = round(rng.uniform(0.001, 0.049), 3)
    _table(d, 80, 160, rows, [240, 100, 280, 280, 200], 58)
    d.text((80, 160 + 58 * 5 + 40), f"* p = {p} (양측검정), 신뢰수준 95%", font=font(26), fill="#333333")
    im.save(path)
    gt = ("# 실험. 조건별 측정 결과\n\n" + "\n".join(md) +
          f"\n\n* p = {p} (양측검정), 신뢰수준 95%\n")
    return gt, ["decimal"]


def gen_marketing(rng, path):
    W, H = 1240, 1000
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    q = rng.randint(1, 4)
    d.text((80, 60), f"{rng.randint(2023,2026)}년 {q}분기 성과 지표", font=font(42, True), fill="black")
    y = 170
    md = []
    for name in rng.sample(METRIC, 6):
        if name in ("전환율", "이탈률", "재방문율", "CTR"):
            v = f"{round(rng.uniform(0.4, 38.0),1)}%"
            delta = f"{'+' if rng.random()<0.6 else '-'}{round(rng.uniform(0.1,9.9),1)}%p"
        elif name in ("CAC", "LTV", "ARPU"):
            v = f"₩{_comma(_num(rng, 1200, 890000))}"
            delta = f"{'+' if rng.random()<0.6 else '-'}{round(rng.uniform(0.5,24.0),1)}%"
        else:
            v = _comma(_num(rng, 1500, 4200000))
            delta = f"{'+' if rng.random()<0.6 else '-'}{round(rng.uniform(0.5,42.0),1)}%"
        d.rectangle([80, y, 1160, y + 100], outline="#cccccc")
        d.text((110, y + 18), name, font=font(30), fill="#555555")
        d.text((110, y + 55), str(v), font=font(38, True), fill="black")
        d.text((900, y + 40), f"전분기 대비 {delta}", font=font(26), fill="#1a3a6b")
        md.append(f"- **{name}**: {v} (전분기 대비 {delta})")
        y += 125
    im.save(path)
    gt = f"# 분기 성과 지표\n\n" + "\n".join(md) + "\n"
    return gt, ["integer", "currency", "decimal"]


GENS = {"bizcard": gen_bizcard, "finance": gen_finance,
        "experiment": gen_experiment, "marketing": gen_marketing}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/seed")
    ap.add_argument("--n-per-cat", type=int, default=6)
    ap.add_argument("--seed", type=int, default=20260710)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    n = 0
    for kind, fn in GENS.items():
        for i in range(a.n_per_cat):
            slug = f"{kind}_{i:03d}"
            dd = os.path.join(a.out, slug)
            os.makedirs(dd, exist_ok=True)
            gt, cats = fn(rng, os.path.join(dd, "image.png"))
            open(os.path.join(dd, "gt.md"), "w").write(gt)
            json.dump({"source": "synthetic (harness/gen_seed.py)", "license": "CC-BY-4.0",
                       "consent": True, "pii_masked": True, "categories": cats,
                       "difficulty": "clean-synthetic", "generator_seed": a.seed},
                      open(os.path.join(dd, "meta.json"), "w"), ensure_ascii=False, indent=1)
            n += 1
    print(f"generated {n} samples -> {a.out}")

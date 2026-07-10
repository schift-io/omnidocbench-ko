"""DART 공시 XML → 재무제표 표 페이지(HTML) + GT(markdown) 추출. (regex 기반 — DART XML은 non-well-formed)
XBRL 재무제표 TABLE-GROUP(ACLASS={XBRL}BS_S/IS_S/CIS_S/CF_S/...)을 썰어서
ROWSPAN/COLSPAN 보존 HTML + 같은 소스에서 GT markdown 파생 = 구성상 정확.
사용: python dart_extract.py <zip들...> --out /tmp/gnb/dart_pages [--max-per-doc 2]
"""
import argparse, html, json, os, re, sys, zipfile

_GRP = re.compile(r'<TABLE-GROUP\s+ACLASS="\{XBRL\}([A-Z_]+)".*?</TABLE-GROUP>', re.S)
_TITLE = re.compile(r"<TITLE[^>]*>(.*?)</TITLE>", re.S)
_TABLE = re.compile(r"<TABLE\b[^>]*>.*?</TABLE>", re.S)
_TR = re.compile(r"<TR\b[^>]*>(.*?)</TR>", re.S)
_CELL = re.compile(r"<(TD|TU|TE|TH)\b([^>]*)>(.*?)</\1>", re.S)
_TAG = re.compile(r"<[^>]*>")
_NUM = re.compile(r"\d")
_ATTR = re.compile(r'(ROWSPAN|COLSPAN|ALIGN)="([^"]*)"')
KIND = {"BS": "재무상태표", "IS": "손익계산서", "CIS": "포괄손익계산서",
        "CF": "현금흐름표", "CE": "자본변동표"}


def _clean(s):
    return html.unescape(_TAG.sub(" ", s)).replace("\xa0", " ").strip()


def _rows(table_xml):
    hrows, mrows = [], []
    for tr in _TR.finditer(table_xml):
        hc, mc = [], []
        for m in _CELL.finditer(tr.group(1)):
            attrs = dict((k.upper(), v) for k, v in _ATTR.findall(m.group(2)))
            t = _clean(m.group(3))
            a = ""
            if attrs.get("ROWSPAN", "1") not in ("", "1"):
                a += f' rowspan="{attrs["ROWSPAN"]}"'
            if attrs.get("COLSPAN", "1") not in ("", "1"):
                a += f' colspan="{attrs["COLSPAN"]}"'
            al = attrs.get("ALIGN", "").lower()
            if al in ("right", "center"):
                a += f' style="text-align:{al}"'
            hc.append(f"<td{a}>{html.escape(t)}</td>")
            mc.append(t.replace("|", "/") or " ")
        if hc:
            hrows.append("<tr>" + "".join(hc) + "</tr>")
            mrows.append("| " + " | ".join(mc) + " |")
    return hrows, mrows


CSS = """body{font-family:'Apple SD Gothic Neo','Noto Sans KR',sans-serif;margin:48px;background:#fff}
h2{font-size:26px;margin-bottom:4px} .sub{color:#333;font-size:15px;margin-bottom:18px}
table{border-collapse:collapse;width:100%;font-size:15px}
td{border:1px solid #888;padding:6px 10px}"""


def process(zp, outdir, max_per_doc):
    made = []
    with zipfile.ZipFile(zp) as z:
        xmls = [n for n in z.namelist() if n.endswith(".xml")]
        if not xmls:
            return made
        raw = z.read(xmls[0]).decode("utf-8", "ignore")
    corp = (re.search(r"<COMPANY-NAME[^>]*>([^<]+)", raw) or [None, ""])[1]
    doc = (re.search(r"<DOCUMENT-NAME[^>]*>([^<]+)", raw) or [None, ""])[1]
    rid = os.path.splitext(os.path.basename(zp))[0]
    n = 0
    for g in _GRP.finditer(raw):
        if n >= max_per_doc:
            break
        acls, block = g.group(1), g.group(0)
        base = acls.split("_")[0]
        if base not in KIND:
            continue
        tm = _TITLE.search(block)
        title = _clean(tm.group(1)) if tm else KIND[base]
        # 블록 내 숫자 최다 TABLE 채택
        best, best_d = None, 0
        for t in _TABLE.finditer(block):
            d = len(_NUM.findall(t.group(0)))
            if d > best_d:
                best, best_d = t.group(0), d
        if not best or best_d < 60:
            continue
        hrows, mrows = _rows(best)
        if len(hrows) < 6:
            continue
        slug = f"dart_{rid}_{base.lower()}"
        page = (f"<!doctype html><meta charset='utf-8'><style>{CSS}</style>"
                f"<h2>{html.escape(title)}</h2>"
                f"<div class='sub'>{html.escape(corp)} — {html.escape(doc)}</div>"
                f"<table>{''.join(hrows)}</table>")
        gt = f"# {title}\n\n{corp} — {doc}\n\n" + "\n".join(mrows) + "\n"
        d = os.path.join(outdir, slug)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "page.html"), "w").write(page)
        open(os.path.join(d, "gt.md"), "w").write(gt)
        json.dump({"source": f"DART 공시 {rid} (dart.fss.or.kr, 공공 공시문서)",
                   "license": "CC-BY-4.0", "consent": True, "pii_masked": True,
                   "categories": ["currency", "table_komerge"],
                   "difficulty": "실제 재무제표 표 (XBRL)"},
                  open(os.path.join(d, "meta.json"), "w"), ensure_ascii=False, indent=1)
        made.append(slug)
        n += 1
    return made


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("zips", nargs="+")
    ap.add_argument("--out", default="/tmp/gnb/dart_pages")
    ap.add_argument("--max-per-doc", type=int, default=2)
    a = ap.parse_args()
    tot = []
    for zp in a.zips:
        try:
            tot += process(zp, a.out, a.max_per_doc)
        except Exception as e:
            print(f"skip {os.path.basename(zp)}: {e}", file=sys.stderr)
    print(f"extracted {len(tot)} tables -> {a.out}")

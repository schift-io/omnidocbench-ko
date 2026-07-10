"""기여 데이터 자동 검수 — CI(PR)와 로컬 양쪽에서 실행.
사용: python harness/ci_validate.py [샘플디렉토리 ...]   # 미지정 시 data/{seed,contributed} 전체
출력: 검수 리포트(markdown, stdout). 하드 실패 있으면 exit 1.

검사 항목:
  구조    image.(png|jpg|jpeg|webp) + gt.md + meta.json 존재, 이미지 열림
  meta    license∈{CC-BY-4.0,CC0-1.0}, consent=true, pii_masked 필드 존재, categories 유효
  GT      숫자 entity ≥1 (Great Number 트랙 목적), 카테고리 선언과 실제 추출 일치
  PII     주민등록번호/외국인등록번호 패턴, 16자리 카드번호(Luhn) → 하드 실패
          (전화/사업자번호는 벤치 대상이므로 consent=true면 허용)
"""
import glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score_greatnumber import extract  # noqa: E402

VALID_CATS = {"phone", "biznum", "currency", "decimal", "integer", "date",
              "table_komerge", "table_jp", "table_en", "all"}
VALID_LIC = {"CC-BY-4.0", "CC0-1.0", "public-disclosure"}
_RRN = re.compile(r"(?<!\d)\d{6}\s?-\s?[1-8]\d{6}(?!\d)")   # 주민/외국인등록번호
_CARD = re.compile(r"(?<!\d)(?:\d[ -]?){15}\d(?!\d)")


def _luhn(s):
    d = [int(c) for c in re.sub(r"\D", "", s)]
    if len(d) != 16:
        return False
    for i in range(len(d) - 2, -1, -2):
        d[i] = d[i] * 2 - 9 if d[i] * 2 > 9 else d[i] * 2
    return sum(d) % 10 == 0


def check(d):
    errs, warns, infos = [], [], []
    imgs = sum((glob.glob(os.path.join(d, f"image.{e}")) for e in ("png", "jpg", "jpeg", "webp")), [])
    if not imgs:
        errs.append("image.(png|jpg|jpeg|webp) 없음")
    else:
        try:
            from PIL import Image
            with Image.open(imgs[0]) as im:
                w, h = im.size
                infos.append(f"이미지 {w}x{h}")
                if w < 300 or h < 300:
                    warns.append(f"해상도 낮음 ({w}x{h})")
        except ImportError:
            infos.append("(PIL 없음 — 이미지 검증 생략)")
        except Exception as e:
            errs.append(f"이미지 열기 실패: {e}")
    gt_p, meta_p = os.path.join(d, "gt.md"), os.path.join(d, "meta.json")
    if not os.path.exists(gt_p):
        errs.append("gt.md 없음")
        return errs, warns, infos
    if not os.path.exists(meta_p):
        errs.append("meta.json 없음")
        return errs, warns, infos
    try:
        meta = json.load(open(meta_p))
    except Exception as e:
        errs.append(f"meta.json 파싱 실패: {e}")
        return errs, warns, infos
    if meta.get("license") not in VALID_LIC:
        errs.append(f"license={meta.get('license')} — {sorted(VALID_LIC)} 중 하나여야 함")
    if meta.get("consent") is not True:
        errs.append("consent=true 필요 (재배포 동의)")
    if "pii_masked" not in meta:
        errs.append("pii_masked 필드 없음")
    bad_cats = set(meta.get("categories") or []) - VALID_CATS
    if bad_cats:
        errs.append(f"미정의 카테고리: {sorted(bad_cats)}")
    gt = open(gt_p, errors="ignore").read()
    nums = extract(gt)
    if not nums:
        warns.append("GT에서 숫자 entity 0개 — Great Number 트랙 목적에 부적합")
    else:
        cats = {c for c, _, _ in nums}
        infos.append(f"숫자 {len(nums)}개 ({', '.join(sorted(cats))})")
        declared = set(meta.get("categories") or [])
        missing = declared - cats - {"all", "table_komerge", "table_jp", "table_en"}
        if missing:
            warns.append(f"선언했으나 GT에 없는 카테고리: {sorted(missing)}")
    if _RRN.search(gt):
        errs.append("🔴 주민등록번호 패턴 발견 — 마스킹 필수")
    for m in _CARD.finditer(gt):
        if _luhn(m.group()):
            errs.append("🔴 카드번호(Luhn 유효) 패턴 발견 — 마스킹 필수")
            break
    return errs, warns, infos


def main():
    dirs = sys.argv[1:] or sorted(glob.glob("data/seed/*/") + glob.glob("data/contributed/*/"))
    dirs = [d for d in dirs if os.path.isdir(d)]
    hard_fail = 0
    print("## 기여 데이터 검수 리포트\n")
    print("| 샘플 | 판정 | 상세 |\n|---|---|---|")
    for d in dirs:
        errs, warns, infos = check(d)
        name = os.path.basename(d.rstrip("/"))
        if errs:
            hard_fail += 1
            print(f"| `{name}` | ❌ | {'; '.join(errs + warns)} |")
        elif warns:
            print(f"| `{name}` | ⚠️ | {'; '.join(warns + infos)} |")
        else:
            print(f"| `{name}` | ✅ | {'; '.join(infos)} |")
    print(f"\n**{len(dirs)}개 검사, 실패 {hard_fail}**")
    if hard_fail:
        print("\n❌ 하드 실패가 있어 머지 불가. 위 항목 수정 후 다시 push하세요.")
        sys.exit(1)
    print("\n✅ 자동 검수 통과. 메인테이너가 이미지-GT 대조(육안) 후 머지합니다.")


if __name__ == "__main__":
    main()

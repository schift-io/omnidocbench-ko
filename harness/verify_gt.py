"""GT 크로스체크 — 기여된 GT가 원본 이미지와 맞는지 독립 엔진으로 검증.
기여자가 준 GT 자체가 오타일 수 있다. 벤치의 GT가 틀리면 벤치 전체가 무너지므로,
원본 이미지를 독립 OCR(Gemini)로 읽어 GT 숫자와 대조한다:
  일치   → GT 신뢰 (두 독립 소스 합의)
  불일치 → 육안 확인 대상으로 리포트 (자동 reject 아님 — 엔진이 틀렸을 수도 있음)

사용: GEMINI_API_KEY=... python harness/verify_gt.py <샘플디렉토리 ...>
CI에서는 repo secret으로 실행 (fork PR에는 secret이 없어 skip — 메인테이너가 로컬 실행).
"""
import base64, collections, glob, json, os, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score_greatnumber import extract  # noqa: E402

KEY = os.environ.get("GEMINI_API_KEY")
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
PROMPT = ("이 문서 이미지의 모든 텍스트를 읽기 순서대로 옮겨 적으세요. "
          "특히 숫자(금액, 전화번호, 소수, 날짜)는 한 글자도 빠짐없이 정확하게. 설명 없이 전사만.")


def ocr(img_path):
    ext = os.path.splitext(img_path)[1].lstrip(".").lower()
    mt = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}[ext]
    b64 = base64.b64encode(open(img_path, "rb").read()).decode()
    body = {"contents": [{"parts": [{"inline_data": {"mime_type": mt, "data": b64}},
                                    {"text": PROMPT}]}]}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
    r = json.load(urllib.request.urlopen(req, timeout=120))
    return "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])


def verify(d):
    imgs = sum((glob.glob(os.path.join(d, f"image.{e}")) for e in ("png", "jpg", "jpeg", "webp")), [])
    gt_p = os.path.join(d, "gt.md")
    if not imgs or not os.path.exists(gt_p):
        return None
    gt_nums = collections.Counter((c, v) for c, v, _ in extract(open(gt_p, errors="ignore").read()))
    try:
        pred = ocr(imgs[0])
    except Exception as e:
        return {"dir": d, "error": str(e)[:120]}
    pr_nums = collections.Counter((c, v) for c, v, _ in extract(pred))
    agree = sum((gt_nums & pr_nums).values())
    only_gt = sorted((gt_nums - pr_nums).elements())
    return {"dir": d, "n_gt": sum(gt_nums.values()), "agree": agree,
            "gt_only": [v for _, v in only_gt][:10]}


def main():
    if not KEY:
        print("GEMINI_API_KEY 없음 — 크로스체크 skip (메인테이너가 로컬에서 실행)")
        return
    dirs = [d for d in sys.argv[1:] if os.path.isdir(d)]
    print("\n## GT 크로스체크 (독립 엔진 대조)\n")
    print("| 샘플 | GT숫자 | 엔진 합의 | 육안 확인 필요 |\n|---|---|---|---|")
    for d in dirs:
        r = verify(d)
        if r is None:
            continue
        name = os.path.basename(d.rstrip("/"))
        if "error" in r:
            print(f"| `{name}` | - | ⚠️ 엔진 호출 실패 | {r['error']} |")
            continue
        ratio = r["agree"] / max(r["n_gt"], 1)
        mark = "✅" if ratio >= 0.9 else ("⚠️" if ratio >= 0.6 else "🔴")
        gaps = ", ".join(f"`{v}`" for v in r["gt_only"]) or "-"
        print(f"| `{name}` | {r['n_gt']} | {mark} {r['agree']}/{r['n_gt']} ({ratio:.0%}) | {gaps} |")
    print("\n불일치 = GT 오타 **또는** 엔진 오독. 메인테이너가 원본 이미지와 대조해 판정.")


if __name__ == "__main__":
    main()

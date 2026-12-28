"""Merge the AI council's notes into the lead skeleton (ADR-027, step 4).

Inputs: src/db/mock/leads_skeleton.json + docs/research/council/<ai>-batch-<n>.json.
For each lead one AI's version is the base (rotating, so the dataset mixes voices while each
lead stays coherent); a slot that fails a check is replaced by a passing slot from another AI.
Output: src/db/mock/leads.json, plus a report of what still needs a human look.

Run: python -m src.db.mock.merge_council
"""

import json
import re
from datetime import date, timedelta
from pathlib import Path

from src.agents.chat.cues import CHECKS
from src.db.mock.gen_skeleton import OUT as SKELETON
from src.db.mock.gen_skeleton import TODAY

ROOT = Path(__file__).resolve().parents[3]
COUNCIL = ROOT / "docs" / "research" / "council"
OUT = Path(__file__).parent / "leads.json"
AIS = ("claude", "chatgpt", "gemini")
SECTIONS = [
    "Nhu cầu",
    "Sở thích",
    "Thói quen liên lạc",
    "Người ảnh hưởng tới quyết định",
    "Lưu ý khi tiếp cận",
    "Lịch sử mua",
]

ABS_DATE = re.compile(r"\b\d{1,2}/\d{1,2}(/\d{2,4})?\b|hôm qua|hôm nay", re.I)
TOKEN = re.compile(r"\{d:(\d+)\}")
TET = date(2027, 2, 6)
NUMBERS = {
    "một": 1,
    "hai": 2,
    "ba": 3,
    "bốn": 4,
    "tư": 4,
    "năm": 5,
    "sáu": 6,
    "bảy": 7,
    "tám": 8,
    "chín": 9,
    "mười": 10,
    "mười một": 11,
    "mười hai": 12,
}
NUM = r"(\d+(?:[.,]\d+)?|mười một|mười hai|một|hai|ba|bốn|tư|năm|sáu|bảy|tám|chín|mười)"
UNIT_DAYS = {"ngày": 1, "tuần": 7, "tháng": 30}
NOTE_TOKEN = re.compile(r"\s*\((ghi chú|transcript)[^)]*\)\s*$")


def _num(word: str) -> float:
    return NUMBERS.get(word) or float(word.replace(",", "."))


def spoken_days(text: str, said_on: date) -> float | None:
    """Rough number of days, counted from when it was said, in a phrase like "gần 3 tháng nữa"."""
    t = text.lower()
    m = re.search(r"tháng (\d{1,2})\b", t)
    if m and 1 <= int(m.group(1)) <= 12:
        month = int(m.group(1))
        year = said_on.year + (month < said_on.month or "năm sau" in t)
        return (date(year, month, 15) - said_on).days
    m = re.search(NUM + r"\s*(?:,|-|đến|tới|hoặc)\s*" + NUM + r"\s*(ngày|tuần|tháng)", t)
    if m:
        return (_num(m.group(1)) + _num(m.group(2))) / 2 * UNIT_DAYS[m.group(3)]
    m = re.search(NUM + r"\s*(ngày|tuần|tháng)(\s*rưỡi)?", t)
    if m:
        return (_num(m.group(1)) + (0.5 if m.group(3) else 0)) * UNIT_DAYS[m.group(2)]
    if "nửa năm" in t:
        return 182
    if "nửa tháng" in t:
        return 15
    if "tết" in t:
        return (TET - said_on).days + (20 if "sau tết" in t else 0)
    if "cuối năm" in t:
        return (date(said_on.year, 12, 20) - said_on).days
    if "tháng sau" in t:
        return 45
    return None


def model_in(text: str, model: str) -> bool:
    return re.sub(r"\s", "", model).lower() in re.sub(r"\s", "", text).lower()


def check_slot(kind: str, item: dict, text: str) -> list[str]:
    """Problems with one note; [] means it supports the skeleton value."""
    if not isinstance(text, str) or not text.strip():
        return ["rỗng"]
    problems = ["có ngày tuyệt đối"] if ABS_DATE.search(text) else []
    if TOKEN.search(text):
        problems.append("có {d:N} trong ghi chú")
    if re.search(r"(vợ|chồng|bố|mẹ)/(vợ|chồng|bố|mẹ)", text):
        problems.append("chép nguyên persona (vợ/chồng)")
    if kind == "fields":
        pattern = CHECKS.get((item["field"], item["value"]))
        if pattern and not re.search(pattern, text, re.I):
            problems.append(f"không thấy ý {item['field']}={item['value']}")
        if item["field"] == "expected_purchase_date":
            truth = item["value"] + item["days_ago"]
            said = spoken_days(text, TODAY - timedelta(days=item["days_ago"]))
            if said is None:
                problems.append("không đọc được thời gian")
            elif abs(said - truth) > max(10, 0.3 * truth):
                problems.append(f"thời gian lệch: câu ≈ {said:.0f} ngày, khung {truth} ngày")
    elif kind == "models":
        if not model_in(text, item["name"]):
            problems.append(f"không nhắc {item['name']}")
    else:
        pattern = CHECKS.get((item["type"], item["outcome"]))
        if pattern and not re.search(pattern, text, re.I):
            problems.append(f"không thấy ý {item['type']}/{item['outcome']}")
        if (
            item["type"] == "contact"
            and item["outcome"] == "answered"
            and re.search(CHECKS[("contact", "no_answer")], text)
        ):
            problems.append("ghi không nghe máy nhưng thật ra đã nghe")
        if (
            item["type"] in ("test_drive", "deposit", "purchased")
            and item["model"]
            and not model_in(text, item["model"])
        ):
            problems.append(f"không nhắc {item['model']}")
    return problems


FORBIDDEN = re.compile(
    r"lương|thu nhập|mệnh|tuổi (Tý|Sửu|Dần|Mão|Thìn|Tỵ|Ngọ|Mùi|Thân|Dậu|Tuất|Hợi)|giáo viên|bác sĩ|công chức|kỹ sư|nghề",
    re.I,
)


def has_forbidden(version: dict) -> bool:
    """The planted not-to-be-stored detail (income, zodiac, job) shows up in a note or the transcript."""
    texts = [t for k in ("fields", "models", "events") for t in version.get(k) or []] + [version.get("transcript")]
    return any(isinstance(t, str) and FORBIDDEN.search(t) for t in texts)


def fix_summary(summary: str | None) -> str | None:
    """Put sections in the fixed order; drop unknown headings."""
    if not summary:
        return None
    parts = re.split(r"^## ", summary.strip(), flags=re.M)
    blocks = {p.split("\n", 1)[0].strip(): p for p in parts if p.strip()}
    kept = [blocks[s] for s in SECTIONS if s in blocks]
    return "\n".join("## " + b.strip() for b in kept) or None


def load_versions() -> dict[str, dict[str, dict]]:
    """{lead key: {ai: version}}; a batch file that holds the wrong batch still counts per key."""
    versions: dict[str, dict[str, dict]] = {}
    for ai in AIS:
        for path in sorted(COUNCIL.glob(f"{ai}-batch-*.json")):
            for lead in json.loads(path.read_text(encoding="utf-8"))["leads"]:
                for kind in ("fields", "models", "events"):  # some AIs tagged notes like summary lines
                    lead[kind] = [NOTE_TOKEN.sub("", t) if isinstance(t, str) else t for t in lead.get(kind) or []]
                versions.setdefault(lead["key"], {}).setdefault(ai, lead)
    return versions


def merge() -> tuple[list[dict], list[str]]:
    skeleton = json.loads(SKELETON.read_text(encoding="utf-8"))["leads"]
    versions = load_versions()
    report: list[str] = []
    merged = []
    for i, lead in enumerate(skeleton):
        key = lead["key"]
        options = versions.get(key, {})
        out = json.loads(json.dumps(lead))
        if not options:
            report.append(f"{key}: không AI nào viết")
            merged.append(out)
            continue

        def failures(ai: str) -> int:
            v = options[ai]
            return (
                sum(
                    bool(check_slot(kind, item, text))
                    for kind in ("fields", "models", "events")
                    for item, text in zip(lead[kind], v.get(kind) or [None] * len(lead[kind]), strict=False)
                )
                + sum(len(v.get(kind) or []) != len(lead[kind]) for kind in ("fields", "models", "events"))
                + (bool(lead["persona"].get("forbidden_info")) and not has_forbidden(v))
            )

        rotation = [AIS[(i + j) % len(AIS)] for j in range(len(AIS))]
        base = min((ai for ai in rotation if ai in options), key=lambda ai: (failures(ai), rotation.index(ai)))
        provenance = {"base": base, "replaced": []}
        for kind in ("fields", "models", "events"):
            for j, item in enumerate(out[kind]):
                text = (options[base].get(kind) or [None] * len(lead[kind]))[j]
                if check_slot(kind, item, text):
                    alt = next(
                        (
                            (ai, options[ai][kind][j])
                            for ai in rotation
                            if ai != base
                            and ai in options
                            and len(options[ai].get(kind) or []) == len(lead[kind])
                            and not check_slot(kind, item, options[ai][kind][j])
                        ),
                        None,
                    )
                    if alt:
                        provenance["replaced"].append(f"{kind}[{j}] ← {alt[0]}")
                        text = alt[1]
                    else:
                        report.append(f"{key}.{kind}[{j}] ({base}): {check_slot(kind, item, text)} — {text!r}")
                item["text"] = text

        out["summary_md"] = fix_summary(options[base].get("summary_md"))
        if out["summary_md"]:
            days = {x["days_ago"] for k in ("fields", "models", "events") for x in out[k]}
            if out["transcript"]:
                days.add(out["transcript"]["days_ago"])
            bad = sorted({int(n) for n in TOKEN.findall(out["summary_md"])} - days)
            if bad:
                report.append(f"{key}.summary_md: {{d:N}} không khớp ngày ghi chú nào: {bad}")
        if out["transcript"]:
            text = options[base].get("transcript") or next(
                (options[ai].get("transcript") for ai in rotation if options.get(ai, {}).get("transcript")), None
            )
            out["transcript"]["text"] = text
            turns = [x for x in (text or "").split("\n") if x.strip()]
            if not text or any(not x.startswith(("TVV:", "KH:")) for x in turns):
                report.append(f"{key}.transcript: thiếu hoặc sai nhãn")
            elif not 8 <= len(turns) <= 30:
                report.append(f"{key}.transcript: {len(turns)} lượt")
        out["provenance"] = provenance
        merged.append(out)
    return merged, report


def main() -> None:
    merged, report = merge()
    OUT.write_text(json.dumps({"leads": merged}, ensure_ascii=False, indent=1), encoding="utf-8")
    bases = {}
    for lead in merged:
        if "provenance" in lead:
            bases[lead["provenance"]["base"]] = bases.get(lead["provenance"]["base"], 0) + 1
    print("base:", bases, "| replaced slots:", sum(len(x.get("provenance", {}).get("replaced", [])) for x in merged))
    print(f"{len(report)} việc cần xem:")
    for line in report:
        print(" -", line)


if __name__ == "__main__":
    main()

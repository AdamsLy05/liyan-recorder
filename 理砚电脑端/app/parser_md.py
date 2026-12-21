# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""每日记录 markdown 解析器。

格式来源：MyAI/app/src/main/java/com/myai/daily/logic/MarkdownExporter.kt。
输出由两部分组成：
  1. YAML front matter：date / mood / energy / sleep_hours / expense / phone_hours / tags
  2. 正文小节：## 基础状态 / ## 行为流水 / ## 资源与环境 / ## 情绪与反思 / ## 思考题

【关于 0 的语义】导出器在字段为空时，front matter 里会写 `0`（而不是留空）。
因此对"0 在现实中几乎不成立"的字段（睡眠时长、手机时长），我们把 0 当作缺失（None）；
而支出 0 元是完全合理的一天，保留为 0。这一区分写在 _num() 的调用处，避免误伤。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# 全部需要统计完整度的字段（顺序即界面展示顺序）。
TRACKED_FIELDS = [
    "mood", "energy", "sleep_hours", "expense", "phone_hours",
    "sleep_bed", "sleep_wake", "sleep_quality", "mood_word", "phone_top",
    "steps", "sport_min", "body", "done", "delay", "diet", "sport",
]

# 字段中文名（界面/报告展示用）。
FIELD_LABELS = {
    "mood": "心情",
    "energy": "精力",
    "sleep_hours": "睡眠时长",
    "expense": "支出",
    "phone_hours": "手机时长",
    "sleep_bed": "入睡时间",
    "sleep_wake": "起床时间",
    "sleep_quality": "睡眠质量",
    "mood_word": "心情词",
    "phone_top": "手机App",
    "steps": "步数",
    "sport_min": "运动时长",
    "body": "身体",
    "done": "完成",
    "delay": "拖延",
    "diet": "饮食",
    "sport": "运动",
}

_TIME_RE = re.compile(r"(\d{1,2}:\d{2})\s*[-–—]\s*(\d{1,2}:\d{2})")
_QUALITY_RE = re.compile(r"质量\s*(\d+)\s*/\s*10")
_MOODWORD_RE = re.compile(r"^\s*\d+\s*/\s*10\s*[（(](.*?)[）)]")
_ENERGY_RE = re.compile(r"精力[：:]\s*(\d+)\s*/\s*10")
_STEPS_RE = re.compile(r"步数\s*(\d+)")
_SPORTMIN_RE = re.compile(r"运动时长\s*(\d+)")
_PHONETOP_RE = re.compile(r"最多\s*App[：:]\s*(.+)")
_OBJ_SLEEP_RE = re.compile(r"(\d{1,2}:\d{2})\s*入睡\s*/\s*(\d{1,2}:\d{2})\s*醒来")

# 非"每日记录"的 md（备份包/反馈投影/汇总表），统计时跳过，见 load_records_from_dir。
_NON_DAILY_RE = re.compile(r"(backup|feedback|summary|back\\-up|备份|反馈|汇总)", re.IGNORECASE)


@dataclass
class DailyRecord:
    """一条每日记录（字段缺失一律为 None / 空）。"""

    date: str
    mood: Optional[int] = None
    energy: Optional[int] = None
    sleep_hours: Optional[float] = None
    expense: Optional[float] = None
    phone_hours: Optional[float] = None
    tags: List[str] = field(default_factory=list)

    sleep_bed: Optional[str] = None
    sleep_wake: Optional[str] = None
    sleep_quality: Optional[int] = None
    mood_word: Optional[str] = None
    phone_top: Optional[str] = None
    steps: Optional[int] = None
    sport_min: Optional[int] = None

    body: Optional[str] = None
    done: Optional[str] = None
    delay: Optional[str] = None
    diet: Optional[str] = None
    sport: Optional[str] = None
    timeline: Optional[str] = None
    emotion_peak: Optional[str] = None
    redo: Optional[str] = None

    think_text: Optional[str] = None
    think_answer: Optional[str] = None

    source_name: str = ""

    def present(self, key: str) -> bool:
        """某字段是否有值（用于完整度统计）。"""
        val = getattr(self, key, None)
        if isinstance(val, str):
            return bool(val.strip())
        return val is not None

    def field_count(self) -> int:
        """已填写字段数量（分母为 TRACKED_FIELDS 长度）。"""
        return sum(1 for k in TRACKED_FIELDS if self.present(k))


# ----------------------------------------------------------------------
# 解析
# ----------------------------------------------------------------------
def parse_markdown(text: str, source_name: str = "") -> Optional[DailyRecord]:
    """解析一段每日记录的 markdown；无法识别日期时返回 None。"""
    front, body = _split_front_matter(text)
    fm = _parse_front_matter(front)

    date = (fm.get("date") or "").strip()
    if not date:
        date = _date_from_name(source_name)
    if not date:
        return None

    rec = DailyRecord(date=date, source_name=source_name)
    rec.mood = _to_int(fm.get("mood"))
    rec.energy = _to_int(fm.get("energy"))
    rec.sleep_hours = _num(fm.get("sleep_hours"), zero_as_missing=True)
    rec.expense = _num(fm.get("expense"), zero_as_missing=False)
    rec.phone_hours = _num(fm.get("phone_hours"), zero_as_missing=True)
    rec.tags = _parse_tags(fm.get("tags", ""))

    _parse_body(body, rec)
    return rec


def _split_front_matter(text: str) -> Tuple[str, str]:
    """拆出 YAML front matter 与正文。没有 front matter 时 front 为空。"""
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        return "", text
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return "", text
    front = "\n".join(lines[1:end])
    body = "\n".join(lines[end + 1:])
    return front, body


def _parse_front_matter(front: str) -> Dict[str, str]:
    """把 front matter 解析成 键→值 字典（只做浅解析，够用即可）。"""
    out: Dict[str, str] = {}
    for line in front.split("\n"):
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        out[key.strip()] = value.strip()
    return out


def _date_from_name(name: str) -> str:
    """从文件名兜底提取日期（YYYY-MM-DD）。"""
    m = re.search(r"(\d{4}-\d{2}-\d{2})", name)
    return m.group(1) if m else ""


def _parse_tags(raw: str) -> List[str]:
    """解析 `[完成, 运动]` 形式的标签。"""
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        raw = raw[1:-1]
    return [t.strip() for t in raw.split(",") if t.strip()]


def _parse_body(body: str, rec: DailyRecord) -> None:
    """逐行扫描正文，填充明细字段。"""
    lines = body.split("\n")
    bullets: Dict[str, str] = {}
    in_think: Optional[str] = None
    think_quote: Optional[str] = None
    think_answer_lines: List[str] = []

    for line in lines:
        stripped = line.strip()
        # 思考题小节：记录标题后，遇 `>` 引用行取题面，其余作为答案。
        if stripped.startswith("## ") and "思考题" in stripped:
            in_think = stripped
            continue
        if in_think is not None:
            if stripped.startswith("## "):
                in_think = None
            elif stripped.startswith(">"):
                think_quote = stripped[1:].strip()
            elif stripped and not stripped.startswith("#"):
                think_answer_lines.append(stripped)

        m = re.match(r"^-\s*([^：:]+)[：:]\s*(.*)$", stripped)
        if m:
            key = m.group(1).strip()
            val = m.group(2).strip()
            # 同一键只保留第一次出现（配图行会重复出现键名，但格式不同，不会命中）。
            bullets.setdefault(key, val)

    # ---- 从明细行里抽取结构化字段 ----
    sleep_line = bullets.get("睡眠")
    if sleep_line:
        tm = _TIME_RE.search(sleep_line)
        if tm:
            rec.sleep_bed = tm.group(1)
            rec.sleep_wake = tm.group(2)
        qm = _QUALITY_RE.search(sleep_line)
        if qm:
            rec.sleep_quality = int(qm.group(1))

    mood_line = bullets.get("心情")
    if mood_line:
        mm = _MOODWORD_RE.match(mood_line)
        if mm and mm.group(1).strip():
            rec.mood_word = mm.group(1).strip()
        em = _ENERGY_RE.search(mood_line)
        if em and rec.energy is None:
            rec.energy = int(em.group(1))

    phone_line = bullets.get("手机")
    if phone_line:
        pm = _PHONETOP_RE.search(phone_line)
        if pm and pm.group(1).strip() and pm.group(1).strip() != "—":
            rec.phone_top = pm.group(1).strip()

    sport_line = bullets.get("客观运动")
    if sport_line:
        sm = _STEPS_RE.search(sport_line)
        if sm:
            rec.steps = int(sm.group(1))
        spm = _SPORTMIN_RE.search(sport_line)
        if spm:
            rec.sport_min = int(spm.group(1))

    obj_sleep = bullets.get("睡眠（客观）")
    if obj_sleep and rec.sleep_bed is None:
        om = _OBJ_SLEEP_RE.search(obj_sleep)
        if om:
            rec.sleep_bed, rec.sleep_wake = om.group(1), om.group(2)

    rec.body = _clean(bullets.get("身体"))
    rec.done = _clean(bullets.get("完成"))
    rec.delay = _clean(bullets.get("拖延"))
    rec.diet = _clean(bullets.get("饮食"))
    rec.sport = _clean(bullets.get("运动"))
    rec.emotion_peak = _clean(bullets.get("最强波动"))
    rec.redo = _clean(bullets.get("重来会改动"))

    # 时间线：`### 时间线` 之后到下一个 `###` 之间的内容。
    rec.timeline = _extract_timeline(body)

    if think_quote is not None:
        # 题面文本在最后一个冒号之后。
        rec.think_text = think_quote.split("：")[-1].strip() if "：" in think_quote else think_quote
        answer = " ".join(think_answer_lines).strip()
        rec.think_answer = answer if answer and answer != "—" else None


def _extract_timeline(body: str) -> Optional[str]:
    """取「### 时间线」小节正文（直到下一个 ### 或 ## 标题）。"""
    lines = body.split("\n")
    collecting = False
    buf: List[str] = []
    for line in lines:
        s = line.strip()
        if s.startswith("### "):
            if collecting:
                break
            if "时间线" in s:
                collecting = True
                continue
        elif s.startswith("## "):
            if collecting:
                break
        if collecting:
            if s and not s.startswith("!["):
                buf.append(s)
    text = " ".join(buf).strip()
    return text if text and text != "—" else None


def _clean(value: Optional[str]) -> Optional[str]:
    """把 '—' 视作缺失。"""
    if value is None:
        return None
    v = value.strip()
    return None if (v == "" or v == "—") else v


def _to_int(value: Optional[str]) -> Optional[int]:
    if value is None:
        return None
    v = value.strip()
    if v == "" or v == "—":
        return None
    try:
        return int(float(v))
    except ValueError:
        return None


def _num(value: Optional[str], zero_as_missing: bool) -> Optional[float]:
    """解析浮点。zero_as_missing=True 时 0 视为缺失（见文件头说明）。"""
    if value is None:
        return None
    v = value.strip()
    if v == "" or v == "—":
        return None
    try:
        f = float(v)
    except ValueError:
        return None
    if zero_as_missing and f <= 0:
        return None
    return f


# ----------------------------------------------------------------------
# 目录级批量解析
# ----------------------------------------------------------------------
def load_records_from_dir(daily_dir: Path) -> List[DailyRecord]:
    """解析某个目录下全部 .md，按日期升序返回。

    接受两种位置：直接给定 daily/ 目录，或给定其父目录（会自动尝试 daily 子目录）。

    【为什么不收录备份/反馈类文件】App 导出的 `理砚-backup-*.json.md`、
    `理砚-feedback.md` 等也会落在同一目录下。它们没有当日字段，但文件名里
    带日期，会被 _date_from_name 兜底解析成"一条字段全空的记录"，从而虚增
    记录天数、拉低字段完整度。所以这类文件一律不进统计。
    """
    target = daily_dir
    if not target.is_dir():
        alt = daily_dir / "daily"
        if alt.is_dir():
            target = alt
        else:
            return []
    records: List[DailyRecord] = []
    for path in sorted(target.glob("*.md")):
        if _NON_DAILY_RE.search(path.name):
            continue
        try:
            # utf-8-sig：兼容带 BOM 的文件（BOM 会让 front matter 的 "---" 认不出来）
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        rec = parse_markdown(text, source_name=path.name)
        if rec is not None:
            records.append(rec)
    # 去重（同一天可能被抓到多份），保留最后一份。
    by_date: Dict[str, DailyRecord] = {}
    for r in records:
        by_date[r.date] = r
    return sorted(by_date.values(), key=lambda r: r.date)


def find_daily_dir(grab_session: Path) -> Optional[Path]:
    """在抓取会话目录里定位记录文档目录（记录文档/ 或 记录文档/daily/）。

    返回"直接包含 .md 的那一层"，方便调用方喂给 load_records_from_dir。
    """
    candidates = [
        grab_session / "记录文档" / "daily",
        grab_session / "记录文档",
        grab_session / "daily",
        grab_session,
    ]
    for cand in candidates:
        if cand.is_dir() and any(cand.glob("*.md")):
            return cand
    # 退一步：整个会话目录里递归找 .md 最多的目录。
    for cand in [grab_session / "记录文档"]:
        if cand.is_dir():
            return cand
    return None

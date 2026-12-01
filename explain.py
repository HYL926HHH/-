"""把已有槽位填进固定说明。

不读图，不调用模型，不把分数写成事实。
接地校验留到 12-09。schema.py 与 fuse.py 由 B 另交，本文件不依赖它们。
"""

from __future__ import annotations

import math
from dataclasses import dataclass


VERDICT_PHRASES = (
    "线索不足，还不能比较",
    "整图生成的线索更多一些",
    "局部改动的线索更多一些",
    "两类线索都有，或彼此对不上",
)

ROBUSTNESS_KEYS = ("压缩", "裁剪", "截图", "滤镜")

DISCLAIMER = (
    "这是协助核验的线索说明，不是事实结论。"
    "分数只表示线索强弱，不能当作真或假的证明。"
)

MAX_REGIONS = 3

TEMPLATE = """\
结论：{verdict}

整图生成：{ai_note}
这条线的线索强弱：{ai_score}

局部改动：{tamper_note}
这条线的线索强弱：{tamper_score}

可疑区域：
{regions}

稳健性：
{robustness}

{disclaimer}\
"""


@dataclass(frozen=True)
class ExplanationSlots:
    """调用方已经写好的短句。模板只负责装进固定段落。"""

    verdict_phrase: str | None = None
    ai_generation_note: str | None = None
    local_tamper_note: str | None = None
    regions: tuple[str, ...] = ()
    robustness: tuple[tuple[str, str], ...] = ()
    ai_score: float | None = None
    tamper_score: float | None = None


def render_explanation(slots: ExplanationSlots) -> str:
    verdict = _verdict_text(slots.verdict_phrase)
    ai_note = _note_text(slots.ai_generation_note, "整图生成这条线还没有写成说明。")
    tamper_note = _note_text(slots.local_tamper_note, "局部改动这条线还没有写成说明。")
    return TEMPLATE.format(
        verdict=verdict,
        ai_note=ai_note,
        ai_score=_score_text(slots.ai_score),
        tamper_note=tamper_note,
        tamper_score=_score_text(slots.tamper_score),
        regions=_regions_text(slots.regions),
        robustness=_robustness_text(slots.robustness),
        disclaimer=DISCLAIMER,
    )


def _verdict_text(phrase: str | None) -> str:
    if phrase is None:
        return "还没填。"
    if phrase not in VERDICT_PHRASES:
        allowed = "、".join(VERDICT_PHRASES)
        raise ValueError(f"结论句不在模板允许的说法里。允许：{allowed}")
    return phrase


def _note_text(note: str | None, empty: str) -> str:
    if note is None:
        return empty
    text = note.strip()
    if not text:
        raise ValueError("说明是空的")
    return text


def _score_text(value: float | None) -> str:
    if value is None:
        return "未给出。给出时也只表示强弱，不是真伪概率。"
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("线索强弱必须是 0 到 1 的数，或留空")
    if not math.isfinite(value) or not 0 <= float(value) <= 1:
        raise ValueError("线索强弱必须落在 0 到 1")
    return f"{float(value):.2f}。0 到 1，只表示线索强弱，不是真伪概率。"


def _regions_text(regions: tuple[str, ...]) -> str:
    if len(regions) > MAX_REGIONS:
        raise ValueError("模板最多写 3 个可疑区域")
    lines: list[str] = []
    for item in regions:
        text = item.strip()
        if not text:
            raise ValueError("区域说明是空的")
        lines.append(f"- {text}")
    if not lines:
        return "没有标出可疑区域。"
    return "\n".join(lines)


def _robustness_text(items: tuple[tuple[str, str], ...]) -> str:
    found: dict[str, str] = {}
    allowed = "、".join(ROBUSTNESS_KEYS)
    for key, note in items:
        if key not in ROBUSTNESS_KEYS:
            raise ValueError(f"稳健性只接受：{allowed}")
        if key in found:
            raise ValueError(f"稳健性重复：{key}")
        text = note.strip()
        if not text:
            raise ValueError(f"{key} 的说明是空的")
        found[key] = text
    return "\n".join(f"- {key}：{found.get(key, '未评估')}" for key in ROBUSTNESS_KEYS)


def _demo() -> None:
    empty = render_explanation(ExplanationSlots())
    if DISCLAIMER not in empty:
        raise SystemExit("空槽位结果缺少免责句")
    if empty.count("未评估") != len(ROBUSTNESS_KEYS):
        raise SystemExit("空槽位没有把四项稳健性写成未评估")

    filled = render_explanation(
        ExplanationSlots(
            verdict_phrase="局部改动的线索更多一些",
            ai_generation_note="整张图仍像一次拍摄，没有足够的生成痕迹。",
            local_tamper_note="右下角一块边缘和周围对不齐。",
            regions=("右下角一块边缘和周围对不齐。",),
            robustness=(("压缩", "文件经过一次 JPEG 保存，细痕迹可能已经变弱。"),),
            ai_score=0.31,
            tamper_score=0.74,
        )
    )
    if "0.31" not in filled or "0.74" not in filled:
        raise SystemExit("样例没有写入线索强弱")
    if "真伪概率" not in filled:
        raise SystemExit("样例没有标明分数不是真伪概率")

    try:
        render_explanation(ExplanationSlots(verdict_phrase="这张图是假的"))
    except ValueError:
        pass
    else:
        raise SystemExit("模板接受了允许列表之外的结论句")

    print(filled)


if __name__ == "__main__":
    _demo()

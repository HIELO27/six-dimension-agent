"""
考纲加载 —— 读 data/ 下的 md，按 Markdown 标题切段。

切法：
- # / ## 作为路径上下文（如「线性代数 > 第二章 矩阵」），不开新段
- ### / #### 开新段（专业科目切到「章」，公共科目切到「节」）
- 只有标题没正文的空段丢弃
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..config import DATA_DIR

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")


@dataclass
class Segment:
    title: str          # 带路径的完整标题
    content: str        # 正文
    source: str         # 来源文件名

    def __repr__(self) -> str:
        return f"<Segment {self.source} | {self.title} | {len(self.content)}字>"


def load_segments(data_dir=DATA_DIR) -> list[Segment]:
    """载入全部考纲段落。文件不存在时返回空列表，不抛异常。"""
    segments: list[Segment] = []
    for md in sorted(data_dir.glob("*.md")):
        segments.extend(_parse_file(md.read_text(encoding="utf-8"), md.name))
    return segments


def _parse_file(text: str, source: str) -> list[Segment]:
    out: list[Segment] = []
    stack: dict[int, str] = {}
    title = ""
    body: list[str] = []

    def flush() -> None:
        nonlocal title, body
        content = "\n".join(line for line in body if line.strip()).strip()
        if title and content:
            out.append(Segment(title=title, content=content, source=source))
        title, body = "", []

    for line in text.splitlines():
        m = _HEADING_RE.match(line)
        if not m:
            if title:
                body.append(line)
            continue

        level = len(m.group(1))
        heading = m.group(2).strip()
        for lv in [lv for lv in stack if lv >= level]:
            stack.pop(lv, None)
        stack[level] = heading
        if level >= 3:
            flush()
            title = " > ".join(stack[lv] for lv in sorted(stack))
    flush()
    return out

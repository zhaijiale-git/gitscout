from __future__ import annotations
import logging
from pathlib import Path
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

logger = logging.getLogger(__name__)

_SEED = "# 兴趣画像\n\n我关注(初始种子,会随反馈演化):\n\n{bullets}\n\n## 喜欢的特征\n- (待积累)\n\n## 不感兴趣\n- (待积累)\n"

# 强化的系统提示：明确"增量更新"而不是从零重写
_SYS = (
    "你在【增量更新】一个人的 GitHub 兴趣画像 (markdown)。\n\n"
    "## 核心原则\n"
    "1. **以当前画像为基础**：所有已记录的兴趣、领域、偏好都要保留，除非有明确反馈说要删。\n"
    "2. **只做增量修改**：根据新的 👍/👎 反馈，在合适章节追加/微调/删除条目，**不要从零重写整个画像**。\n"
    "3. **保留结构**：保持原有 markdown 的章节结构（如 ## 喜欢的特征 / ## 不感兴趣），新信号归到对应章节。\n"
    "4. **保留事实陈述**：原画像里用户已确认的事实（如使用的编程语言、技术栈）一律保留。\n"
    "5. **冲突优先级**：新反馈与旧画像冲突时，以新反馈为准，但要在原条目旁标注或调整，不要直接删除整段。\n\n"
    "## 输出要求\n"
    "- 只输出更新后的完整画像 markdown 正文，不要有任何前后缀说明文字。\n"
    "- 输出长度应与原画像相近或略长（增量），绝不能大幅缩水。\n"
    "- 不要输出 JSON、对话性回复、解释性文字。"
)


class ProfileStore:
    def __init__(self, path: Path | str, *, seed_keywords: list[str]) -> None:
        self.path = Path(path)
        self.seed_keywords = seed_keywords

    def read(self) -> str:
        if self.path.exists():
            return self.path.read_text(encoding="utf-8")
        return _SEED.format(bullets="\n".join(f"- {k}" for k in self.seed_keywords))

    def write(self, text: str) -> None:
        """原子写：先写临时文件再 rename，防止 read() 读到半写内容。"""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".md.tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(self.path)  # Windows/Linux 上 Path.replace 都是原子的


def _is_valid_update(new_text: str, old_text: str, *, min_ratio: float = 0.5) -> bool:
    """校验 LLM 输出是否是合理的增量更新。
    防御性检查：避免 LLM 把画像弄丢/弄空/弄成非 markdown。
    """
    if not new_text or not new_text.strip():
        return False  # 空内容
    # 必须像 markdown：至少包含一个 # 或 - 或 * 列表项
    if not any(marker in new_text for marker in ("#", "- ", "* ", "1.")):
        return False
    # 长度不能大幅缩水（默认不少于原长度的 50%）
    if old_text.strip() and len(new_text.strip()) < len(old_text.strip()) * min_ratio:
        return False
    # 不能是 JSON
    stripped = new_text.strip()
    if stripped.startswith(("{", "[")) and stripped.endswith(("}", "]")):
        return False
    return True


def rewrite_profile(model: BaseChatModel, *, current_profile: str, feedback: list[dict]) -> str:
    """根据反馈【增量更新】兴趣画像。

    返回新画像 markdown。如果 LLM 输出明显异常（空/缩水/非 markdown），
    会记录 warning 并返回原画像（防止画像被污染）。
    """
    fb = "\n".join(f"- {f['repo']}: {f['value']}" for f in feedback)
    human = (
        f"## 当前画像\n```markdown\n{current_profile}\n```\n\n"
        f"## 新反馈 (up=喜欢, down=不感兴趣)\n{fb}\n\n"
        f"请基于当前画像【增量更新】（不要从零重写），输出完整的更新后画像 markdown。"
    )
    resp = model.invoke([SystemMessage(content=_SYS), HumanMessage(content=human)])
    new_text = resp.content if isinstance(resp.content, str) else str(resp.content)

    if not _is_valid_update(new_text, current_profile):
        logger.warning(
            "画像更新结果异常（长度 %d → %d，可能不是合法 markdown），保留原画像",
            len(current_profile),
            len(new_text),
        )
        return current_profile
    return new_text

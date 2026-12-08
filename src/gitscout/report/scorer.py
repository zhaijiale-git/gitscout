from __future__ import annotations
import json
import logging
import re
from dataclasses import dataclass
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from gitscout.github.client import Repo

logger = logging.getLogger(__name__)

# 一次送给 LLM 的候选上限：太多会导致输出过长/为空，也浪费 token。
MAX_LLM_CANDIDATES = 40

_SYS = (
    "你是 GitHub 项目推荐编辑。给定候选仓库，为每个仓库打 0~1 的相关度分（分数只用于排序），"
    "并写一段中文项目介绍。\n\n"
    "介绍要求：\n"
    "1. 2~3 段，总字数 100~180 字，信息密度高，不要空泛。\n"
    "2. 第一段：这个项目是什么、解决什么问题、核心能力或技术亮点。\n"
    "3. 第二段：它可能带来的影响、典型应用场景，或它对技术生态的信号；"
    "不要写“对…开发者有价值/有参考意义”这类读者定向句。\n"
    "4. 介绍对象是项目本身，不要评价它与用户/读者兴趣的匹配、关联或适合程度；"
    "不要出现“你/用户/兴趣/契合/符合/命中/适合你/关联/交集”等词，也不要复述用户画像。\n"
    "5. 如果项目与 AI 无关，就客观写它的工程价值和应用场景，不要写"
    "“与 AI 方向没有交集/关联度低”之类的对比。\n"
    "6. 只基于仓库名称、描述、语言、star 做合理推断；不确定的不要编造。\n\n"
    "只输出 JSON 数组：[{\"repo\":\"<full_name>\",\"score\":<float>,\"reason\":\"<中文介绍>\"}]"
)


@dataclass(frozen=True)
class ScoredRepo:
    repo: str
    url: str
    description: str
    stars: int
    language: str
    score: float
    reason: str
    llm_available: bool


def _fallback(cands: list[Repo], top_n: int) -> list[ScoredRepo]:
    return [
        ScoredRepo(
            r.full_name,
            r.url,
            r.description,
            r.stars,
            r.language,
            0.0,
            "(LLM 不可用,按 star 排序)",
            False,
        )
        for r in sorted(cands, key=lambda r: r.stars, reverse=True)[:top_n]
    ]


def score_candidates(
    model: BaseChatModel, *, profile_text: str, candidates: list[Repo], top_n: int
) -> list[ScoredRepo]:
    """LLM 打分排序，失败时回退 star 排序。"""
    if not candidates:
        return []
    # 候选太多会让 LLM 输出过长甚至为空；先按 star 取前 N 个再打分。
    candidates = sorted(candidates, key=lambda r: r.stars, reverse=True)[:MAX_LLM_CANDIDATES]
    payload = [
        {
            "repo": r.full_name,
            "stars": r.stars,
            "language": r.language,
            "description": r.description,
        }
        for r in candidates
    ]
    human = f"画像:\n{profile_text}\n\n候选:\n{json.dumps(payload, ensure_ascii=False)}"
    for attempt in range(2):
        try:
            resp = model.invoke([SystemMessage(content=_SYS), HumanMessage(content=human)])
            raw = resp.content if isinstance(resp.content, str) else str(resp.content)
            raw = (raw or "").strip()
            # 兼容模型把 JSON 包在 ```json ... ``` 里的情况
            if raw.startswith("```"):
                raw = re.sub(r"^```(?:json)?\s*", "", raw)
                raw = re.sub(r"\s*```$", "", raw)
            start, end = raw.find("["), raw.rfind("]")
            if start != -1 and end > start:
                raw = raw[start:end + 1]
            scored = json.loads(raw)
            idx = {r.full_name: r for r in candidates}
            out = []
            for it in scored:
                r = idx.get(it["repo"])
                if r:
                    out.append(
                        ScoredRepo(
                            r.full_name,
                            r.url,
                            r.description,
                            r.stars,
                            r.language,
                            float(it["score"]),
                            str(it["reason"]),
                            True,
                        )
                    )
            if not out:
                if attempt == 0:
                    logger.warning("LLM 打分结果全部不匹配候选,重试一次")
                    continue
                logger.warning("LLM 打分结果全部不匹配候选,回退 star 排序")
                return _fallback(candidates, top_n)
            out.sort(key=lambda s: s.score, reverse=True)
            return out[:top_n]
        except Exception:  # noqa: BLE001 — 第一次失败重试，第二次回退
            if attempt == 0:
                logger.warning("打分失败,重试一次", exc_info=True)
                continue
            logger.warning("打分失败,回退 star", exc_info=True)
            return _fallback(candidates, top_n)
    return _fallback(candidates, top_n)

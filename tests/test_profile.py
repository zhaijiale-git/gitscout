from gitscout.memory.profile import ProfileStore, rewrite_profile


def test_seed_when_missing(tmp_path):
    assert "RAG" in ProfileStore(tmp_path / "p.md", seed_keywords=["AI agent", "RAG"]).read()


def test_roundtrip(tmp_path):
    ps = ProfileStore(tmp_path / "p.md", seed_keywords=["x"])
    ps.write("# 画像\n喜欢 Rust")
    assert ps.read() == "# 画像\n喜欢 Rust"


class _FakeModel:
    def invoke(self, messages):
        from langchain_core.messages import AIMessage

        return AIMessage(content="# 兴趣画像\n\n## 关注\n- AI agent\n- 多模态\n\n## 喜欢的特征\n- Rust 后端\n\n## 不感兴趣\n- (待积累)\n")


def test_rewrite(tmp_path):
    out = rewrite_profile(
        _FakeModel(),
        current_profile="# 兴趣画像\n\n## 关注\n- AI agent\n\n## 喜欢的特征\n- (待积累)\n\n## 不感兴趣\n- (待积累)\n",
        feedback=[{"repo": "a/b", "value": "up"}],
    )
    assert "多模态" in out  # 增量新增了
    assert "AI agent" in out  # 原有保留


# ---------- 防护机制：异常 LLM 输出不应污染画像 ----------

class _EmptyModel:
    def invoke(self, m):
        from langchain_core.messages import AIMessage

        return AIMessage(content="")


def test_rewrite_empty_keeps_original():
    """LLM 返回空时，保留原画像不被清空。"""
    original = "# 兴趣画像\n\n## 关注\n- AI agent\n- RAG\n\n## 喜欢的特征\n- Rust 后端\n"
    out = rewrite_profile(_EmptyModel(), current_profile=original, feedback=[{"repo": "a/b", "value": "up"}])
    assert out == original


class _ShrinkModel:
    def invoke(self, m):
        from langchain_core.messages import AIMessage

        return AIMessage(content="# 画像\n- x")  # 大幅缩水


def test_rewrite_shrunk_keeps_original():
    """LLM 返回内容大幅缩水时，保留原画像。"""
    original = "# 兴趣画像\n\n## 关注\n- AI agent\n- RAG\n- 多模态\n- 机器人\n\n## 喜欢的特征\n- Rust 后端\n- 简洁文档\n\n## 不感兴趣\n- PHP\n"
    out = rewrite_profile(_ShrinkModel(), current_profile=original, feedback=[{"repo": "a/b", "value": "up"}])
    assert out == original  # 保护机制生效


class _JsonModel:
    def invoke(self, m):
        from langchain_core.messages import AIMessage

        return AIMessage(content='{"profile": "some json instead of markdown"}')


def test_rewrite_json_keeps_original():
    """LLM 误返回 JSON 时，保留原画像。"""
    original = "# 兴趣画像\n\n## 关注\n- AI agent\n- RAG\n- 多模态\n"
    out = rewrite_profile(_JsonModel(), current_profile=original, feedback=[{"repo": "a/b", "value": "up"}])
    assert out == original  # 保护机制生效

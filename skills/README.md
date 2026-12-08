# Gitscout Skills

v1 留空,加 skill 时在此建 `<name>/SKILL.md` 并把 `runner` 的 `skills_paths` 设为 `["/skills/"]`。

## 如何添加 Skill

1. 在 `skills/<name>/` 下创建 `SKILL.md`
2. 在 `main.py` 中将 `skills_paths` 设为 `["/skills/"]`
3. 使用 FilesystemBackend 或 StateBackend 提供文件

## Skill 格式

参考 Claude Code skills 格式:YAML frontmatter + markdown 正文。

# 公开 Skill 维护

修改、添加、迁移、检查或发布自建 Skill 时，读取[管理 Skill](skills/skill-hub/SKILL.md)。使用已有 Skill 完成业务时直接按它的规则执行。

这里只接收可以公开的个人作品。把用途、作用域、依赖和来源登记在 `catalog.json`。`CATALOG.md` 由 `./hub index --apply` 生成。不要写入内部工具、私有项目名称、个人绝对路径、本机配置和现场数据。

在仓库根目录运行 `./hub check` 和 `uv run --locked python -m unittest discover -s tests`。涉及图表时按 `$document-diagrams` 检查源图和生成结果。提交前运行 `./hub audit`，确认授权后才能发布。

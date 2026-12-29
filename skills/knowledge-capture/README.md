# 知识整理

做完一件事，哪些经验值得下次再用？先把结论和证据位置记成一条候选，过几天再决定接受、延后或放弃。原始材料留在原项目，候选保存在自己指定的本机 SQLite 目录。

这是早期版本。接受候选会把发布状态记为 `queued`，到这一步就停下。正式笔记仍需另行整理。

## 试着留下一个检查方法

准备 Node.js 和 `sqlite3` 命令行工具。在本目录新建 `candidate.json`，填入一个不含现场信息的示例。

```json
{
  "schema_version": 1,
  "id": "kc-20260101-example",
  "project_id": "demo",
  "source_thread": "demo-review",
  "kind": "procedure",
  "review_status": "pending",
  "publication_status": "not_requested",
  "captured_at": "2026-01-01T10:00:00Z",
  "review_after": null,
  "summary": "转换文档后，逐页对照表格边界和分页位置。",
  "evidence_refs": ["demo/checklist.md"]
}
```

下面的第一条命令只做校验。第二条将示例写入本次新建的临时目录。第三条汇总待审数量。

```bash
state="$(mktemp -d)"
node scripts/kc.mjs candidate add --input candidate.json --state-dir "$state"
node scripts/kc.mjs candidate add --input candidate.json --state-dir "$state" --apply
node scripts/kc.mjs digest --state-dir "$state"
```

重复提交同一个 `id` 会返回 `already_exists`。实际使用时，请选用持久的本机目录，先脱敏再记录。审核操作同样默认预览，传入 `--apply` 才会写入。结果以 JSON 输出到终端。可以用 `restore-pending` 将已放弃的候选恢复为待审。工具没有删除命令，变更前请备份状态目录。

[Skill 入口](SKILL.md) · [字段和状态约定](references/contract.md) · [命令行工具](scripts/kc.mjs) · [许可](LICENSE)

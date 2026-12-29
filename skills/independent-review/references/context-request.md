# 上下文请求

仅在评审目标不可读取，或一项必查断言被具体且可能取得的证据阻断时使用。已知规约为 `partial`/`absent`、材料已知不存在或仅能形成受限结论，本身不构成请求理由。写入当前 attempt 目录的 `context-request.md`，写完即停止，不同时生成 `review-result.md`。

```yaml
review_id: "<保持不变>"
attempt: <当前次数>
target_digest: "<保持不变>"
status: context_required
requests:
  - request_id: CR-001
    blocked_assertions: ["A-001"]
    needed_material: "<所需文件、记录、命令结果或事实>"
    reason: "<缺少它为何无法验证>"
    availability_basis: "<为何判断该材料可能取得>"
    minimum_scope: "<最小文件、行、时间窗或查询范围>"
    acceptable_alternative: "<可替代证据；没有则写 none>"
    sensitivity: "<是否可能包含凭证、隐私或受限信息>"
stop_reason: "等待 Host 重建下一 attempt 的完整 Packet"
```

`blocked_assertions` 只能引用 Packet 标记为必查的断言。不得请求完整聊天历史、Generator 私有推理、其他 Reviewer 结论或与被阻断断言无关的“全部文件”。Host 可以拒绝越界请求；拒绝时应在下一 attempt 中说明理由和由此产生的评审限制。

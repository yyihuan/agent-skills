---
name: controlled-pilot
description: Prepare, authorize, execute, and interpret a bounded real-world pilot once an implementation is PILOT_READY and a key uncertainty requires real-environment evidence. Use when deciding whether findings block the current slice or when real targets, credentials, data, permissions, or external side effects are involved; enforce mechanical containment, one complete authorization envelope, stop and recovery conditions, and claim-limited conclusions. Do not use as a substitute for design, implementation, release, deployment, canary, or production expansion.
---

# 受控真实试用

在不扩大用户授权的前提下，把一个已经准备好的可学习切片转为范围受控、可观察、可停止并尽可能可恢复的真实试用，取得能够支持下一步决定的证据。

本 Skill 可以准备和执行试用，但真实副作用只有在当前指令已经提供精确授权，或用户批准完整 authorization envelope 后才允许发生。构建授权、一般性的“继续”或通过评审均不构成真实执行授权。

<!-- diagram-source: references/pilot-state.mmd -->
![受控试用状态](./references/pilot-state.svg)

## 触发与边界

在以下情况使用：

- `$progressive-delivery` 已到达 `PILOT_READY`；
- 当前关键不确定性只有真实环境证据才能回答；
- 需要按可达性、后果、可逆性与 containment 判断 finding 是否阻塞当前切片；
- 即将涉及真实目标、凭证、敏感数据、权限或外部副作用；
- 用户明确要求准备、执行、重复或扩大一次受控试用。

以下情况不进入执行：

- 尚无能回答真实问题的切片、反馈契约或相称的虚拟证据；
- 当前任务只是设计、实现、独立评审、发布或生产扩容；
- 真实目标、动作、权限边界或风险 owner 不清楚；
- 不可逆、影响第三方、监管或权利相关的后果缺少项目专用门禁；
- 用户或项目规则禁止真实试用。

高风险系统仍可使用本 Skill 把问题具体化，或设计 read-only、shadow、隔离副本等低影响证据步骤；它不替代当前环境中适用的部署、canary、合规或领域验证能力。按能力动态发现这些流程，不写死第三方 Skill 名称。

## 1. 验证入口

进入 `PILOT_ASSESSMENT` 前确认：

- 真实问题和本轮要支持的决定明确；
- 当前切片具有业务链与证据链价值，不是仅能启动的 demo；
- 主张、已有证据和仍需真实环境回答的缺口明确；
- 反馈契约定义了数据来源、可信度检查、继续/停止判据和证据位置；
- 项目 `AGENTS.md`、runbook、测试与 Hook 的真实系统边界已读取；
- 停止、清理和恢复路径与潜在后果相称。

任一关键项缺失时返回 `$progressive-delivery` 或适当的前置能力，不通过缩小到无价值的 demo 强行进入试用。

## 2. Finding 与 containment

执行前必须读取 [Finding 与 containment](references/findings-and-containment.md)，逐项记录：

- 当前切片的可达性；
- 后果与可逆性；
- 证据和不确定性；
- 当前处置。

Severity 只描述潜在影响，不直接决定是否阻塞。可达性未知且潜在后果重大时按 blocker 处理。Agent 不能自行接受风险；owner exception 必须有明确责任人、范围、条件、到期或复审点。

只有机制强制、经过绕过验证、fail-closed、可观察且不破坏试用价值的限制，才能标为 `contained-for-pilot`。人工再次确认不能把实际可达路径变成机械不可达。

## 3. 授权门

准备执行时读取 [授权与执行协议](references/authorization-and-execution.md)，生成一个完整 authorization envelope。

全局默认在 `PILOT_READY → AUTHORIZED` 时向用户询问一次。当前指令或可追溯为有权用户/受信项目指令的规则已经提供精确、未过期且覆盖本轮动作的授权时，可以直接满足该门；授权范围内不为低价值步骤重复询问。

以下变化必须重新授权：

- 目标或对象数量；
- 动作、参数或预期副作用；
- 权限、凭证或数据敏感度；
- 频率、并发、超时、成本或自动化程度；
- containment、停止或恢复能力；
- 可逆性或第三方影响。

项目可以提高门槛、禁止试用，或为严格枚举的低风险 envelope 预授权；Agent 不得将模糊授权解释为更大范围。

## 4. 执行与观察

仅在 `AUTHORIZED` 状态执行，并且：

- 从同一不可变的结构化操作派生用户所见动作、实际执行与审计记录；不能只依赖一段展示命令推断真实语义；
- 使用用户通过独立安全路径提供的专用、最低权限、可撤销凭证；Agent 不读取、打印、保存或推断凭证；
- 严格保持在已授权目标、动作、数据、数量、并发、时限和成本内；
- 在执行前后使用独立状态或外部观测核对副作用；
- containment、审计或观测失败时 fail closed；
- 不因一次成功自动重复、扩散或扩大范围。

出现协议定义的停止条件时立即进入 `STOPPED`，保留证据，执行已授权且仍安全的停止或恢复动作，然后报告；不要为了得到完整结果继续运行。

## 5. 形成结论

试用结束后输出：

- 实际执行的 envelope 与任何偏差；
- 反馈契约中的数据完整性和可信度判断；
- 每项主张得到的证据、未支持项和仍未知项；
- finding 的新处置及未关闭的 expansion/release gate；
- 已执行的停止、清理和恢复检查；
- 当前证据支持的下一步决定；
- 本轮成功仍不能证明什么；
- 若建议扩大，只允许扩大一个受控维度及其新授权和证据要求。

成功只证明当前 envelope、当前时间和当前环境下的限定结论，不等于 production-ready、安全完成或风险接受。

## 停止条件

出现以下任一立即停止：

- 实际目标、动作或副作用与展示或授权不一致；
- 重复、重放、并发或残余执行超出 envelope；
- 凭证泄漏迹象或异常认证行为；
- 审计、反馈或独立状态核对缺失、失真或互相矛盾；
- containment 失效、可被绕过或从机械不可达变为可达；
- 发生不可恢复状态，或恢复路径不再可信；
- 成本、时限、对象数量或影响范围接近或超过上限；
- 用户撤销授权，或项目门禁要求停止。

## 与其他流程的关系

- `$progressive-delivery` 负责构建、虚拟证据、主 Agent 协作和到达 `PILOT_READY`；
- `$independent-review` 负责独立 Reviewer 的目标、规约、Packet 和上下文协议；
- 当前环境的调查、部署、canary、合规与领域流程负责各自阶段，本 Skill 只传递受控试用的 envelope、证据和剩余 gate。

## 验证本 Skill

修改或评估本 Skill 时，使用 [行为用例](references/behavior-cases.md) 做独立前向测试；它们是期望行为，不是运行时检查清单。

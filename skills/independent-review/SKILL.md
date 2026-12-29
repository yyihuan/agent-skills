---
name: independent-review
description: Prepare and conduct an independent review when one agent or model evaluates another agent's generated code, design, plan, specification, document, analysis, or other artifact. Use when work is split into generator and reviewer roles, especially across models or isolated subagents, and route by the user-specified review target type while preserving evaluation separation with a minimal structured packet and on-demand evidence.
---

# 独立评审

让 Reviewer 基于明确的评审对象和书面规约形成独立判断，不继承 Generator 的推理路径、预期结论或其他 Reviewer 的意见。

<!-- diagram-source: references/review-routing.mmd -->
![评审路由](./references/review-routing.svg)

## 准备

1. 重新读取当前目标适用的 `AGENTS.md` 指令链；记录实际读取的文件，不依赖旧快照。
2. 分开确定：
   - `review_target`：本轮要判断的具体产物；
   - `review_basis`：PRD、设计文档、契约、阶段目标、任务清单、测试方案、验收标准等现有书面规约；
   - `basis_status`：`complete`、`partial` 或 `absent`；
   - `review_mode`：`full` 或 `limited`，以及允许和禁止形成的结论。
3. 明确评审要支持的决定、评审范围、排除项、权限边界、完成条件和材料风险；不要用这些字段重复目标产物自身的业务目标、范围或验收标准。
4. 发现结构化代码图谱能力。若项目已有可用图谱，检查其新鲜度；陈旧时先更新，再把资源位置和适用范围写入 Packet。若工具存在但项目未初始化，不擅自建立图谱；若无相关能力，明确记录而不伪造。
5. 实际选择 Reviewer 前读取[当前模型映射](../progressive-delivery/references/model-routing.md)。多个 Reviewer 必须保持独立上下文，在各自完成前不得获知其他 Reviewer 的结论。

## 选择 Packet

以用户本轮指定的评审对象为准，不以仓库是否存在代码代替目标判断。目标不明确时，先确认目标，不启动 Reviewer。

- 实现、diff、构建产物或迁移结果：读取 [公共协议](references/packet-common.md) 和 [实现评审](references/packet-implementation.md)。
- 架构、技术方案、产品/交互设计稿或实施计划：读取 [公共协议](references/packet-common.md) 和 [设计评审](references/packet-design.md)。
- PRD、需求、契约、阶段开发规约、测试方案或验收标准：读取 [公共协议](references/packet-common.md) 和 [规约评审](references/packet-spec.md)。
- 报告、分析、运行手册、一般文档或其他明确产物：读取 [公共协议](references/packet-common.md) 和 [通用产物评审](references/packet-artifact.md)。

多层产物同时存在时，选择用户要求评审的产物作为 `review_target`，将相关上游文档作为 `review_basis`。上游规约缺失不自动改变 Packet 类型；可以进行受限评审，但必须标出无法验证的结论。

同一文件混合多种内容时，按本轮要判断的方面路由：定义“做什么、为何做、如何验收”的规范性内容属于规约；提出“如何组织、设计或实施”的内容属于设计；描述、分析或指导既有对象使用的内容属于通用产物。若用户未指定且没有明确主目标，先确认评审方面，不按文件名猜测。

## 前置能力发现

没有可冻结的书面评审对象，或规约缺失到无法判断目标是否成立时，不生成伪评审 Packet：

1. 描述当前缺少的能力，例如问题澄清、产品探索、规约编写、范围审查或技术设计。
2. 检查当前会话可用 Skill、已安装插件能力及适用 `AGENTS.md` 路由，按 Skill 的描述发现匹配项。
3. 找到匹配项时，向用户说明为何匹配并提议具体 Skill；存在多个候选时说明差异。不要在本 Skill 中写死第三方 Skill 名称。
4. 没有匹配项时，明确说明能力缺口，并询问用户是补充材料、允许当前 Agent 先产出前置文档，还是停止。
5. 未经用户确认，不自动切换到发现、写规约或设计流程。

前置流程新建了评审对象时，基于新目标建立新的 `review_id`；它不是原评审的上下文补充。

## 构建交接

1. 合并公共模板和一个场景模板，生成单一、自包含的 `review-packet.md`；Reviewer 不需要读取模板集合。
2. 从刚读取的 `AGENTS.md` 中提取适用规则的名称、来源路径、任务级应用和检查点；不要复制核心原则定义或维护原则快照。
3. 传递足以验证的最小信息、带目标/规约引用的结构化断言及证据指针。可独立寻址的材料只给稳定定位；只有无法独立定位、且在核对任何断言前必需的最小内容才直接写入。默认排除完整对话、Generator 私有推理、预期裁决、无关仓库材料、未经筛选的原始日志和其他 Reviewer 的结论。
4. 明确告诉 Reviewer 上下文扩展协议。生成 Packet 时，从 [上下文请求](references/context-request.md) 这个唯一来源注入当前格式和本 attempt 的绝对输出路径；这是派生副本，不另行维护第二套协议。

## 上下文扩展

已知规约为 `partial` 或 `absent` 时，Reviewer 应按 `review_mode` 完成受限评审，不因“不完整”本身请求上下文。只有目标不可读取，或某项必查断言被一份具体且可能取得的证据阻断时，才把请求写入当前 attempt 目录的 `context-request.md`；写完即停止，不生成 `review-result.md`。已知不存在的材料应记为缺口和结论限制，不反复请求。

Host 收到请求后：

1. 判断请求是否与当前断言和评审范围相关；
2. 按需取证并重建完整 Packet，而不是追加聊天历史；
3. 保持 `review_id` 和 `target_digest` 不变，将 `attempt` 加一；
4. 启动全新 Reviewer 会话，只传新的交接文档，不复用旧会话；
5. 同一请求重复、目标发生变化或三次 attempt 仍不能收敛时，停止并报告评审不完整。

## Reviewer 输出

要求 Reviewer 将材料发现、事实、推断和假设分开。每项实质性发现至少包含严重度、受影响目标、规约依据、观察证据、建议处理、未验证项和剩余不确定性。多个 Reviewer 的一致意见不是证明；最终综合必须重新核对关键断言，并保留分歧。

## 分歧裁决

多个 Reviewer 全部完成后，主 Agent 先回到评审对象、书面规约和原始证据核对分歧。若可信结论仍实质冲突、重要判断仍高度不确定，或用户明确要求裁决，按[当前模型映射](../progressive-delivery/references/model-routing.md)中的裁决者协议，把原 Packet、各 Reviewer 的最终结果、争议证据和待裁决问题发送到已登记的长期裁决任务。

裁决发生在独立评审完成之后，不是新的 Reviewer attempt，不改变 `review_id`、`attempt` 或 `target_digest`。裁决者可以看到各方最终结论；未完成独立评审前不得提前把同业结论注入 Reviewer。主 Agent 仍负责核对裁决依据、识别用户专属决定并形成最终综合。

## 边界

本 Skill 定义信息协议和路由，不保证机械隔离。stdout 隐藏、超时、文件系统权限、进程限制、结果 Schema 和原子发布必须由确定性 Runner 实现。指定 Reviewer 不可用时，将评审标为 `partial` 或 `incomplete`，不得静默替换模型。

# Packet 公共协议

将本模板与且仅与一个场景模板合并，生成 Reviewer 实际收到的单一 `review-packet.md`。可独立寻址的材料使用稳定路径、版本和定位信息；只有无法独立定位、且在核对任何断言前必需的最小内容才直接写入。

## 身份与完整性

- `review_id`：逻辑评审标识。
- `attempt`：同一评审的上下文重建次数，从 `1` 开始。
- `packet_type`：`implementation`、`design`、`spec` 或 `artifact`。
- `target_digest`：冻结目标的稳定摘要；目标变化时创建新评审。
- `prepared_at`：生成时间和时区。
- `output_contract`：当前 attempt 目录及 `context-request.md`、`review-result.md` 的绝对输出路径；从权威 `context-request.md` 模板注入其当前格式，使 Packet 自包含。该注入内容是临时派生副本，不是新的维护来源。

## 评审对象与书面规约

- `review_target`：目标类型、位置、版本/基线、冻结范围和读取方式。
- `review_basis`：以稳定 ID 逐项列出相关 PRD、设计、契约、阶段目标、任务、测试方案和验收标准；注明权威性、版本、与目标的关系及冲突。
- `basis_status`：`complete`、`partial` 或 `absent`，并说明它限制哪些判断。
- `review_mode`：`full` 或 `limited`。明确本轮允许形成、禁止形成的结论；`partial` 或 `absent` 不等于无法评审。
- `review_purpose`：本轮评审要回答的问题或支持的决定，不重复目标产物自身的业务目标。
- `review_scope_and_authority`：评审包含项、排除项和 Reviewer 权限边界，不重复目标产物描述的产品/领域范围。
- `review_completion`：必须核对的断言与维度、受限模式下允许的结论，以及本轮必须遵守的安全或重大风险约束。目标自身的验收标准和风险定义仍以 `review_basis` 及场景字段为权威来源。

## 动态规则

- `instruction_sources`：Reviewer 必须重新读取的 `AGENTS.md` 等规范文件的绝对路径。
- `applicable_rules`：只写规则名称、来源、任务级应用和具体检查点，不复制规则定义。

## 结构化上下文

- `architecture_and_dependencies`：理解目标必需的边界、接口和依赖关系。
- `graph_context`：图谱工具/资源是否可用、是否已初始化、最后更新依据、可查询范围及局限。图谱只用于导航，不替代源文件证据。
- `assertions`：待验证的具体断言；为每项分配稳定 ID，标明是否必查，并以 `target_refs` 和 `basis_refs` 指向目标位置及规约 ID；没有依据时显式留空。
- `evidence`：断言 ID 到源路径、命令摘要、测量或其他证据的映射；区分直接证据和二手摘要。
- `checks_and_results`：已执行的测试、检查或取证，及其精确结果、环境、失败和未执行原因。
- `uncertainties_and_gaps`：完成上述检查后仍存在的未验证假设、缺失证据、已知限制和受其影响的结论。

## Reviewer 行为协议

- 独立检查目标、规约和证据，不推测 Generator 的推理或迎合其结论。
- 将事实、推断和假设分开；重要判断引用具体目标和规约依据。
- 场景模板的“重点检查”是最低和常见检查面，不是穷举清单；根据书面规约、目标特征和风险扩展，但不得擅自扩大评审权限。
- 已知规约不完整或不存在时，按 `review_mode` 给出受限结论，不把缺失本身变成上下文请求。
- 只有目标不可读取，或一项必查断言被具体且可能取得的证据阻断时，才按 `output_contract` 中的格式和固定路径写入请求文件后停止；已知不存在的材料记为缺口，不重复请求。
- 材料足够时，只写 `review-result.md`，不要同时生成上下文请求。

## 输出格式

先给出 `PASS`、`PASS_WITH_CONCERNS`、`FAIL` 或 `INCOMPLETE`，并限定在 `review_mode` 允许的结论内：`PASS` 表示必查断言均得到支持且无重大问题；`PASS_WITH_CONCERNS` 表示结论可成立但仍有重要问题或不确定性；`FAIL` 表示违反必需规约或存在重大缺陷；`INCOMPLETE` 表示目标不可评审，或必查断言因无法取得的关键证据而不能完成。每项发现记录：

- 严重度和受影响目标；
- 违反或支持的书面规约；
- 观察证据及事实/推断/假设分类；
- 建议处理和验证方法；
- 剩余不确定性与置信度。

最后列出已核对断言、未核对断言和本轮实际读取的材料。不得把另一 Reviewer 的一致意见当作证据。

## 默认排除

不传完整对话、Generator 私有推理、预期裁决、其他 Reviewer 结果、无关仓库内容或未经筛选的原始日志。只有当过程本身是评审对象时，才传递最小必要的过程记录。

# Finding 与 containment

在判断 finding 是否阻塞当前真实试用切片时读取。

## 三个独立维度

不要用一个标签同时表达风险事实和处置决定。

### 可达性

- `reachable`：在当前冻结的目标、参数、权限和执行路径内可以发生；
- `mechanically-excluded`：由机制强制排除，且已验证正常、负向和绕过路径；
- `conditional`：仅在明确条件下可达，条件能被观察但尚未完全机械排除；
- `unknown`：当前证据不足以判断。

### 后果与可逆性

- `unassessed`：当前证据不足以判断后果范围或恢复可信度；
- `bounded-reversible`：影响局部、有界且恢复已验证；
- `material-reversible`：影响明显，但有可信恢复路径；
- `irreversible-or-third-party`：不可逆，或可能影响他人、共享资源与外部系统；
- `regulatory-or-rights-impacting`：医疗、财务、法律、隐私、合规或基本权利影响。

### 当前处置

- `pilot-blocker`：当前 envelope 不得执行；
- `contained-for-pilot`：当前切片内由验证过的机制隔离，扩大范围前重新判断；
- `expansion-gate`：不阻塞当前切片，但重复、扩大、发布或提高自动化前必须关闭；
- `observation-needed`：只有真实反馈才能判断，且观察本身不会使重大风险可达；
- `time-bounded-owner-exception`：责任人明确接受限定风险，记录范围、条件、到期或复审点；
- `not-applicable`：有证据证明与当前切片无关。

Severity 可以作为后果线索，但不能替代上述三维判断。一个低 severity 的可达重复写入可能阻塞；一个高 severity 的硬关闭路径可能只是 expansion gate。

## 处置规则

- 可达性或后果为 `unknown` / `unassessed`，且未由完整机械 containment 排除：`pilot-blocker`；
- `reachable` 且可能越权、泄漏、重复副作用、目标漂移、不可恢复损坏或证据失真：`pilot-blocker`；
- `conditional` 只有在条件被 envelope 冻结、持续观测并 fail closed 时才可能进入试用；
- 需要真实数据的 finding 只有在观察不会引入其所担心的重大后果时才能标为 `observation-needed`；
- Agent 不得创建一般性的 `accepted-risk`。只有有权责任人才能给出 `time-bounded-owner-exception`；
- 范围、权限、数据、频率、并发、自动化或 containment 变化后，旧处置失效并重新判断。
- 只读、单对象、低 severity 或历史上未出错都不能直接证明后果为 `bounded-reversible`。

## contained-for-pilot 的必要条件

必须同时满足：

- 限制由代码、权限、固定目标、硬拒绝、feature flag、隔离环境或其他机制强制；
- 已验证允许路径、拒绝路径和典型绕过路径；
- 控制失效时 fail closed；
- 运行中能够观察控制是否仍生效；
- 作用范围、解除条件和到期点明确；
- 限制后切片仍能回答原来的真实问题，而不是退化成无价值 demo。

凡当前试用依赖 `mechanically-excluded` 才能继续，无论最终处置写作 `contained-for-pilot`、`expansion-gate` 或其他非阻塞标签，都必须满足上述全部条件；不能用较宽松的处置名称绕过 containment 门槛。

人工复核、提示框或操作手册可以作为附加保护，但不能单独构成机械 containment。

## 不能由额外确认补偿的问题

- 用户看到的动作、目标或参数与实际执行语义不一致；
- 同一批准可能被重放、重复执行或扩大对象；
- 凭证进入 Agent 上下文、日志、输出或持久化文件；
- cancel、revoke 或 rollback 结果与实际副作用矛盾；
- 审计、观测或状态核对失败后系统仍继续；
- 不可逆操作没有可信恢复或隔离路径；
- 真实目标、权限或数据边界不清楚；
- containment 可以被未经验证的旁路绕过。

# independent-review · 独立评审

把一份代码、方案、规约或报告交给没参与写作的 Agent 检查。它拿到待审版本、判断依据和能查证的材料，交回一份能定位到原文或测试结果的评审意见。

## 写的人知道，读的人看得到吗？

假设导入工具的验收报告里有一句话。

> 断线后重新导入没有产生重复记录。

写报告的人记得自己查过数据库，很容易顺手把这句话读过去。换个没听过前情的读者，手里只有两张“导入成功”的截图，他能确认的只有页面显示了什么。

下面两份材料，只差一次查询。

| 评审能拿到的材料 | 可以判断的事 |
| --- | --- |
| 报告、验收要求、两张成功截图 | 报告提出了什么结论，截图能支持到哪一步 |
| 再加同一批次重试前后的逐条查询结果 | 对比记录编号、次数和内容，核对这个批次有没有重复 |

作者原先打算证明什么、另一位评审觉得能不能过，都先留在外面。这样，读者需要补哪一条证据就容易说清了。

## 一次评审留下什么

- [评审材料](references/packet-common.md)合成一份 `review-packet.md`，标出版本、范围、书面依据和待核对的说法。
- 材料足够时，评审写出 `review-result.md`。某条验收要求本来就没有定义时，写清判断的限制。
- 确实存在、但眼下拿不到的关键证据挡住了判断，评审才单独写 `context-request.md` 并停下。补齐后由新会话重新读，避免把上一轮的猜测带进去。

```text
用 $independent-review 检查这份验收报告。
请按验收要求逐条看结论有没有证据，尤其是断线重试那一项。
只看报告和附带的测试记录，不重跑线上任务。
```

<details>
<summary>按评审对象选用哪一份模板</summary>

[实现](references/packet-implementation.md) · [设计](references/packet-design.md) · [规约](references/packet-spec.md) · [报告和其他产物](references/packet-artifact.md)

<!-- diagram-source: references/review-routing.mmd -->
![按对象选模板，材料不全时限定结论，关键证据可补时重建材料交给新会话](references/review-routing.svg)

</details>

需要支持独立会话的宿主。文件权限和进程隔离要靠运行环境落实。通过[合集](../../README.md)安装时，管理器会同时装上提供[角色选择规则](../progressive-delivery/references/model-routing.md)的 `progressive-delivery`。

[执行规则](SKILL.md) · [怎样请求补充证据](references/context-request.md) · [这个导入例子怎样验证](../progressive-delivery/README.md)

# Agent Skills

我把和 Agent 一起做事时反复用到的方法，整理成了这组 Skill。有些只管一件小事，比如把旧 Word 表格转好。有些花了更久，比如让一个没听过前因后果的读者，指出简历里哪段经历没讲清楚。

下面每个问题都连着一篇短说明和一个例子。

| 我遇到的问题 | Skill | 可以看到什么 |
| --- | --- | --- |
| 想做个练唱歌的工具，第一版先做什么？ | [无知审判](https://github.com/yyihuan/ignorance-trial-skill) | 一个会改变原型方向的问题 |
| 怎样让读者看懂频谱上一根线的变化？ | [教学讲解文档](https://github.com/yyihuan/explain-artifact-skill) | 从读者的预测写到讲稿和网页 |
| 流程改了，文档里怎么还挂着旧图？ | [文档图表](https://github.com/yyihuan/document-diagrams-skill) | 可审阅的图源、SVG 和过期检查 |
| 同一段经历，简历和求职信各写什么？ | [牛马](https://github.com/yyihuan/reincarnate-niuma-skill) | 两遍读简历，保留两封信来比较 |
| 旧表格还要接着填，签字栏能留下来吗？ | [Word 转档](skills/doc-to-docx-word/README.md) | 本机另存的 DOCX 和需要复看的版面细节 |
| 一张 DOI 清单里，还有哪些论文没拿到？ | [按 DOI 下载论文](skills/openpaper-download/README.md) | 先核对已有 PDF，再分批处理缺项 |
| 今天总结的经验，过几天还值得留下吗？ | [知识整理](skills/knowledge-capture/README.md) | 本机保存待审候选，逐条决定去留 |
| 一张标签上有好几个码，怎么逐个核对？ | [二维码与条码识别](skills/qr-reader/README.md) | 单张识别和按图片汇总的批量结果 |
| 导入成功却断了线，再点一次会怎样？ | [渐进交付](skills/progressive-delivery/README.md) | 能复现故障、查到实际结果的验证办法 |
| 两张成功截图，能证明数据没有写重吗？ | [独立评审](skills/independent-review/README.md) | 一份标明依据和缺口的评审意见 |
| 说好只试一条，怎样约束自动重试？ | [受控试用](skills/controlled-pilot/README.md) | 试用范围、停止条件和事后核对办法 |
| 两个项目用同一个 Skill，改哪一份才生效？ | [Skill 管理](skills/skill-hub/README.md) | 源码、安装入口和发布版本的对应关系 |

查安装名称、依赖和适用范围，见[完整目录](CATALOG.md)。已有独立发布历史的项目以 Git 子模块保留，合集固定各自的提交。

## 开始使用

需要 macOS 或 Linux、Git、uv 和 Python 3.11 或更新版本。uv 按锁文件准备检查工具的环境。仓库管理器只使用标准库和 PyYAML。

```bash
git clone --recurse-submodules https://github.com/yyihuan/agent-skills.git
cd agent-skills
./hub list
./hub check
./hub install skill-hub --to "$HOME/.codex/skills"
./hub install skill-hub --to "$HOME/.codex/skills" --apply
```

已有非递归检出时，先运行 `git submodule update --init --recursive`。安装命令建立链接并在仓库外登记，遇到已有实体或不同目标会停止。需要渲染图表时，在 `skills/document-diagrams` 中运行 `npm ci --ignore-scripts`，再从项目根目录执行渲染器。其他条目的依赖见目录。

### 让 Agent 自动选用管理入口

安装后，在需要的全局或项目 `AGENTS.md` 里加入一句路由。把链接换成该环境中实际的入口。

> 创建、维护、迁移、检查安装路径或发布自建 Skill 时，先读取 `$skill-hub`。只使用已有 Skill 办事时不触发管理流程。

这句路由与 Skill 描述负责匹配请求。实际提交和推送可以另用下方的 Git Hook 核对。工具不会后台扫描，也不会自动上传。

<details>
<summary>展开查看从收录到发布的流程图</summary>

![Skill 从归属判断到安装和远端核验的分支](docs/diagrams/skill-lifecycle.svg)

</details>

## 维护

在[管理入口](skills/skill-hub/SKILL.md)查看完整规则。`./hub` 默认管理本仓库。管理独立集合时，将 `--repo 目录` 放在子命令之前。个人绝对路径、安装记录和上游链接只存本机。

| 操作 | 命令 |
| --- | --- |
| 只读扫描指定目录 | `./hub scan "$HOME/.codex/skills" "$HOME/.agents/skills"` |
| 已在源码目录创建新条目后预览登记 | `./hub register my-example --title 示例 --scope project --needs Python` |
| 更新生成目录 | `./hub index --apply` |
| 链接到项目的技能根目录 | `./hub install skill-hub --to /path/to/project/.agents/skills --apply` |
| 对比原项目导出项 | `./hub sync 标识` |
| 检查目录、依赖和图表摘要 | `./hub check` |
| 在维护机额外检查旧入口和本机依赖 | `./hub check --local` |
| 预览缺失的原名入口 | `./hub repair` |
| 安装本地 Git Hook 前预览 | `./hub protect` |
| 检查已暂存文件 | `./hub audit` |
| 通过 GitHub CLI 核对可见性、main 和子模块 | `./hub verify` |

`register`、`index`、`sync`、`protect`、`repair` 和 `install` 默认预览，确认后加 `--apply`。登记用的标识是目录名，宿主变体使用 `宿主/名称`。`--needs` 说明外部条件。要一起安装同库 Skill，请加 `--requires 标识`，多个依赖可重复传入。清单中的 `requires` 会检查循环和全局安装范围。`linked` 条目由原项目生成，通过对比阻止两份代码各自演化。

例如，项目 Skill 要安装同级的图表工具时，先创建 `skills/my-example/SKILL.md`，再运行下列预览。确认后重复命令并加 `--apply`。

```bash
./hub register my-example --title 示例 --scope project --needs Node.js --requires document-diagrams
```

`install --apply` 同时更新 `../.local/installations.json`，可用 `check --local` 检测断链。各仓库按 `owner/repo` 分开记录。`links` 从入口绝对路径或 `~/` 路径映射到相对仓库的目标路径。`sources` 从导出项标识映射到上游目录，`dependencies` 列出本机必需文件。后两项由维护者按实际环境填写，自动安装保留其他记录。

私有集合可以用 `--requires-public 标识` 登记对本公开合集的依赖。两库并排检出后，安装时一次核对全部目标，入口按各自归属登记。公开的 `linked` 条目可以直接安装仓库中的副本。维护机若已配置上游，就链接上游源码，并在本机检查时核对导出版本。

需要联动个人目录时，可在管理仓库的 Git 本地配置中，将 `skillhub.catalogHook` 设为工作区 `../.local/` 内可信程序的绝对路径。默认关闭。程序须由当前用户拥有，其他人不可写。管理本库和并排检出的集合时，`register --apply`、`index --apply`、`sync --apply` 或 `check --local` 成功后，工具会在工作区根目录运行该程序并传入 `--no-open`。程序失败时，管理操作已经完成，修复后用 `check --local` 重试即可。普通预览和 `check` 保持只读。移除配置用 `git config --local --unset skillhub.catalogHook`。

手册原件混有现场记录时，只收录人工审阅后的通用部分。本机记录的可选 `reviewed_copies` 用副本的库内相对路径作键，分别记录 `source`（本机原件路径）、`source_sha256` 和 `copy_sha256`。任一端内容改变都会使 `check --local` 提示复核。两份摘要分别从各自的完整文件字节计算，禁止直接同步未审阅的原件。

### 发布前

在准备接管 Hook 的检出中执行 `./hub protect --apply`。它会核对远端，将本仓库及已登记子模块的发布对象和可见性绑定到各自的本地 Git 配置，遇到已有其他 Hook 时停止。运行检查要能找到 Python 3、Git 和已登录的 `gh`。本机 Hook 不会随克隆自动启用。

- 提交时检查实际索引和提交说明，阻止未登记条目、符号链接、凭据特征和不应提交的文件。
- 推送时核对目标地址、GitHub 上的实际可见性和每一条待发提交的文件与说明。集合仓库只允许当前 `main` 的新增或快进更新。独立子仓库也支持当前开发分支的同名推送，以及为已发布到 `main` 的提交增加版本标签。先推子模块，再提交和推送集合中对应的指针。
- 这些规则只能覆盖本地 Git 入口，也只能识别一部分敏感特征。逐项审阅待发差异与新增提交，尤其留意内部用途、真实身份及授权范围。网络或身份核对失败时不要跳过检查。

### 恢复和验证

运行 `./hub repair` 预览要补回的链接。只处理一处时可加 `--only 原入口绝对路径`。读过本机记录并核对目标后，加 `--apply` 执行，再用 `./hub check --local` 核对。该命令只恢复已登记且消失的文件或目录链接，保留旧名称。父目录缺失、目标不在已登记源码内、入口已被占用或已有断链时会停止，须先核对原物。

撤销安装时先用 `readlink` 核对目标，只移除本次建立的链接，保留源码。从本机记录的 `links` 移除对应键，重新运行 `check --local`。迁移过原目录时，先保留当前变化，再从该轮本机记录恢复原目录。移动仓库后需重新核对绝对链接和 Hook 路径。撤销 Hook 时只恢复本次设置的仓库级 `core.hooksPath` 和 `skillhub.*`，保留先前配置。

```bash
uv run --locked python -m unittest discover -s tests
node skills/document-diagrams/scripts/diagram.mjs check-all docs/diagrams
node skills/document-diagrams/scripts/diagram.mjs check README.md
```

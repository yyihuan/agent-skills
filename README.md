# Agent Skills

在一处维护自己的 Skill，让原项目继续从熟悉的路径调用。查找用途和依赖，请看[全部 Skill](CATALOG.md)。已有独立发布历史的 Skill 作为 Git 子模块保留，各自的版本由本仓库固定。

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

![Skill 从归属判断到安装和远端核验的分支](docs/diagrams/skill-lifecycle.svg)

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

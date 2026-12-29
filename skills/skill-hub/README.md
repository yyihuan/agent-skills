# skill-hub · 找到正在用的那一份 Skill

把散在不同项目里的 Skill 集中维护，原项目仍从熟悉的路径调用。它能查出一个入口实际指向哪里、还缺什么依赖，以及 GitHub 上发布的是哪一版。

## 为什么要留住旧入口

同一份工具要给两个项目用。把它复制过去很快，麻烦在下次修好一个问题时才出现。两个目录都叫同一个名字，今天运行的究竟是哪一份？

现在我把可共用的源码放在一处，旧位置留一个链接。需要独立发版的项目保留自己的 Git 历史，合集只记录用的是哪次提交。还有些工具必须和原项目一起跑，就从原项目维护，在收录时核对两边的文件。

## 看一次安装预览

在[合集](../../README.md)根目录运行。下面几条命令都只查看结果。

```bash
./hub list
./hub check
./hub install independent-review --to "$HOME/.codex/skills"
```

最后一行只点名了一个 Skill，预览却会列出两个入口。因为 [independent-review](../independent-review/README.md) 要读取 [progressive-delivery](../progressive-delivery/README.md) 里的角色选择规则，少装后者，评审时就找不到依据了。已有同名实体或指向别处的链接时，工具会停下来保留原物。

确认位置后，给安装命令加 `--apply` 才会建立链接。以后发现旧入口消失，可以先运行 `./hub repair` 看会补回哪些路径。在有本机记录的维护环境里，`./hub check --local` 还会核对链接目标和外部依赖。

<details>
<summary>从收录到发布，哪些东西会留在本机</summary>

归属不清的材料先留在本机。个人路径和安装记录也留在仓库外。发布前检查这次要提交的文件和远端可见性，推送后再回读 GitHub 上的提交。

![按源码归属选择位置，检查依赖、暂存内容和远端可见性后才发布](../../docs/diagrams/skill-lifecycle.svg)

</details>

管理命令需要 Git、uv 和 Python 3.11 或更新版本，GitHub 核验还需要已登录的 `gh`。工具在合集根目录，单独复制本文件夹不会带上管理器。

[Agent 执行规则](SKILL.md) · [安装、维护与恢复](../../README.md) · [用途和依赖清单](../../CATALOG.md)

# Skill 目录

由 `catalog.json` 生成。修改登记信息后运行 `hub index --apply`。

| Skill | 用途 | 适用范围 | 源码 | 依赖或前提 |
| --- | --- | --- | --- | --- |
| [skill-hub](./skills/skill-hub/SKILL.md) | 自建 Skill 的收录、迁移、检查与发布 | 通用 | 本仓库 | Git、uv。核验远端时还需 gh |
| [progressive-delivery](./skills/progressive-delivery/SKILL.md) | 组织实现、验证、反馈和交接 | 通用 | 本仓库 | 本机模型映射可选，按任务联用独立评审与受控试用 |
| [controlled-pilot](./skills/controlled-pilot/SKILL.md) | 界定真实试用范围和授权条件 | 通用 | 本仓库 | 由目标项目提供执行权限与恢复方案 |
| [independent-review](./skills/independent-review/SKILL.md) | 隔离生成与评审材料，形成可复查的判断 | 通用 | 本仓库 | 同级 progressive-delivery 的模型映射 |
| [doc-to-docx-word](./skills/doc-to-docx-word/SKILL.md) | 保留版式，将旧 Word 文档转换为 DOCX | 通用 | 本仓库 | macOS、Microsoft Word、Python 3 |
| [document-diagrams](https://github.com/yyihuan/document-diagrams-skill) | 从 Mermaid 源图生成并检查 SVG | 通用 | 独立仓库 | Node.js、npm ci |
| [explain-artifact](https://github.com/yyihuan/explain-artifact-skill) | 从读者的问题出发组织讲稿和 HTML | 通用 | 独立仓库 | 按需联用图表与澄清 Skill |
| [ignorance-trial](https://github.com/yyihuan/ignorance-trial-skill) | 识别会改变决策的未知条件 | 通用 | 独立仓库 | 仅重建阅读页需要 Python 和 Pandoc |
| [reincarnate-niuma](https://github.com/yyihuan/reincarnate-niuma-skill) | 按岗位选择经历，准备简历和求职信 | 通用 | 独立仓库 | 候选人的事实材料只放在申请项目 |
| [openpaper-download](./skills/openpaper-download/SKILL.md) | 按 DOI 清单分批下载论文，核对已有 PDF | 项目 | 本仓库 | Node.js、Playwright 与本地浏览器 |
| [knowledge-capture](./skills/knowledge-capture/SKILL.md) | 把可复用的经验整理成待审知识，手动决定是否保留 | 原项目 | 原项目导出 | Node.js、sqlite3，候选记录保存在指定的本机目录 |
| [qr-reader](./skills/qr-reader/SKILL.md) | 从单张或多张图片中读取二维码和条形码 | WorkBuddy | 本仓库 | uv、Python 3.11+、OpenCV、pyzbar、Pillow 和系统 ZBar |

---
name: qr-reader
license: MIT + NO CLAUDE (MITNC-1.0) — see LICENSE
description: 二维码/条形码识别 Skill。用于从图片中读取 QR Code、Code128 等各类条码信息。支持单张识别和批量处理，输出文本或 JSON 格式结果。
---

# 二维码识别 Skill

## 功能概述

从图片中识别二维码、条形码，提取其中的文本信息（如序列号、URL 等）。

## 触发条件

满足以下任一条件时加载本 Skill：
- 用户要求"识别二维码"、"读取条形码"、"扫码"
- 用户上传图片并要求提取其中的序列号/编码
- 需要批量处理多张图片中的条码

## 工作流程

### 第一步：确认图片

确认用户已提供图片，或请用户上传。

### 第二步：运行识别脚本

先把 `skill_dir` 设为当前 Skill 目录，例如 `skill_dir="$HOME/.workbuddy/skills/qr-reader"`。选择单张或批量模式，输出文件按当前工作目录解析。

**单张图片识别：**
```bash
uv run --project "$skill_dir" --locked python "$skill_dir"/scripts/read_qr.py -i <图片路径> --json
```

**批量识别（多张图片）：**
```bash
uv run --project "$skill_dir" --locked python "$skill_dir"/scripts/batch_read_qr.py <图片1> <图片2> ... -o result.json
```


### 第三步：解析结果

脚本输出 JSON 格式结果，包含：
- `data`: 条码内容（如序列号）
- `type`: 条码类型（QRCODE, CODE128, CODE39 等）

### 第四步：反馈结果

向用户展示识别到的内容。如果识别失败，建议：
- 检查图片清晰度
- 尝试更高分辨率的图片
- 调整拍摄角度重新拍照

## 依赖安装

首次使用前运行锁定依赖的安装检查。使用该 Skill 的独立 Python 环境。

```bash
# 自动安装
"$skill_dir/scripts/setup.sh"

```

macOS 用户可能需要先安装系统库：
```bash
brew install zbar
```

## 参考资料

详见[使用说明](references/usage.md)。

## 注意事项

- 识别成功率取决于图片清晰度
- 脚本已内置多种图像预处理方法提高识别率
- 对于无法识别的码，建议手动输入

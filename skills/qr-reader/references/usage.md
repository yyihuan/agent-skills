# 二维码识别 Skill 使用参考

## 功能

识别图片中的二维码、条形码，支持：
- QR Code
- Code 128
- Code 39
- EAN/UPC
- 等多种常见码型

## 环境要求

- Python 3.11+
- uv (Python 包管理器)
- 依赖库: opencv-python-headless, pyzbar, Pillow，另需系统 ZBar

## 安装

```bash
cd ~/.workbuddy/skills/qr-reader
./scripts/setup.sh
```


## 使用方式

### 单张图片识别

```bash
uv run --locked python scripts/read_qr.py -i /path/to/image.jpg
```

输出示例：
```
共识别到 2 个码:

[1] 类型: QRCODE
    内容: SN123456789

[2] 类型: CODE128
    内容: 9876543210
```

### JSON 格式输出

```bash
uv run --locked python scripts/read_qr.py -i image.jpg --json
```

### 批量识别

```bash
# 识别多张图片
uv run --locked python scripts/batch_read_qr.py img1.jpg img2.jpg img3.jpg

# 保存结果到 JSON
uv run --locked python scripts/batch_read_qr.py *.jpg -o results.json

# 仅显示汇总
uv run --locked python scripts/batch_read_qr.py *.jpg --summary
```

## 识别技巧

1. **图片清晰度**：二维码/条形码区域越清晰，识别率越高
2. **光线均匀**：避免反光或过暗
3. **多角度尝试**：如果识别失败，可尝试轻微旋转图片
4. **预处理**：脚本已内置多种图像预处理方法（灰度、模糊、二值化）

## 常见问题

### 识别失败

- 检查图片是否模糊
- 确认码型是否被遮挡
- 尝试更高分辨率的图片

### 依赖安装失败

```bash
# macOS 可能需要安装 zbar 库
brew install zbar

# Linux
sudo apt-get install libzbar0
```

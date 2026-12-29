# 从照片里读取二维码和条形码

一张标签照片上可能同时印着商品码和序列号。这个工具在本机对图片做几次不同的预处理，按内容去重，列出每个码的类型和文本。要登记序列号时，再对照标签确认该抄哪一串。

## 先试一张，再看一批

准备 uv、Python 3.11 或更高版本和系统 ZBar。macOS 可用 `brew install zbar` 安装系统库。从这个目录运行以下命令，把示例文件名换成自己的图片。

```bash
./scripts/setup.sh
uv run --locked python scripts/read_qr.py -i label.jpg --json
uv run --locked python scripts/batch_read_qr.py label.jpg box.png -o results.json
```

单张结果里，`type` 对应码型，`data` 是读出的内容。批量结果按文件列出读到的码，便于回看某一张照片。例如两张里只有一张读到码，先找 `codes` 为空的那一项，检查原图清晰度、反光和边缘是否完整。

识别脚本在本机读取照片。条码文本可能含有网址或个人信息，先核实内容，再决定是否打开或分享。

[Skill 入口](SKILL.md) · [用法和排错](references/usage.md) · [单张脚本](scripts/read_qr.py) · [批量脚本](scripts/batch_read_qr.py) · [许可](LICENSE)

# doc-to-docx-word · 用 Mac 上的 Word 转旧表格

给它一份旧版 `.doc`，它会调用本机的 Microsoft Word 另存为 `.docx`，然后检查新文件里有没有正文。适合要接着填表、改模板，或交给 Python 处理的老文档。

我留这个小工具，主要是因为表格。把一张申请表里的字全读出来并不难。难的是“签名”后面那一大片空白，转完还得在原来的位置。

## 转一份试试

需要 macOS、Python 3 和安装在 `/Applications` 下的 Microsoft Word。脚本用系统自带的 `osascript` 控制 Word，无需额外安装 Python 包。建议先保存并关闭其他正在编辑的文档，转换时脚本会操作 Word 的活动文档。

从这个 Skill 的目录运行，文件名换成手头的旧表格。

```bash
python3 scripts/convert_doc_to_docx.py "申请表.doc"
```

成功后会打印新文件的路径，原件旁边多出一份 `申请表.docx`。要把转换结果单独放到另一个目录，可以指定输出位置。

```bash
python3 scripts/convert_doc_to_docx.py "申请表.doc" -o "副本/申请表.docx"
```

默认遇到同名输出就停下。只有明确要替换旧输出时才用 `--force`，它会在转换前删除旧输出。Word 若弹出访问或安全提示，需要先在应用里处理。

## 转好以后我会看哪里

脚本会检查文件非空、能作为 ZIP 打开，并且同时含有 `[Content_Types].xml` 和 `word/document.xml`。这些检查能发现空文件和一些格式错误。

交表前我还会把两份文档并排打开，看合并单元格有没有拆开、签字栏有没有挤到下一页、页眉是否还在。要按单元格填数据，再用后续程序实际读一次表格。

[转换脚本](scripts/convert_doc_to_docx.py) · [Agent 使用说明](SKILL.md) · [更多 Skill](../../README.md)

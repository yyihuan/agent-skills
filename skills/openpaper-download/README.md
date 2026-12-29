# 按 DOI 下载论文

复查一张参考文献表时，手边往往已经有几篇 PDF。这个工具会合并重复 DOI，检查输出目录里已有的文件，再把缺少的论文分批打开。结束时可以逐篇核对哪些已保存、哪些没有找到、哪些还在等待。

## 从两条重复的 DOI 开始

假设 `dois.txt` 里有一行 DOI 和一行指向同一篇文章的 DOI 网址。即使写法和大小写不同，脚本也只安排一次。若本地已有符合检查条件的 PDF，会显示 `existing`，这篇无需打开浏览器。

在当前目录运行以下命令。第一条只显示帮助，第二条会把待查询的 DOI 发送到 `sci-hub.jp`。只填写允许从该来源取得的材料。

```bash
node scripts/download.mjs --help
node scripts/download.mjs --file dois.txt --out ./papers
```

使用近期版本的 Node.js 和 npm。首次需要浏览器时，脚本会按需安装 Playwright 和浏览器。默认由本人操作窗口。遇到人机验证由本人完成，遇到限流或拒绝访问就停下。

## 怎样读结果

- `downloaded` 表示新保存。文件头尾符合 PDF 格式仍有可能拿错文章，引用前对照首页的题名和 DOI。
- `not-found` 表示该来源没找到这篇文章。保留缺项，另查可用来源。
- `invalid-existing` 表示本地文件需要复核，脚本会保留原件。中断后可以用同一张清单续办。

[使用规则和退出码](SKILL.md) · [下载脚本](scripts/download.mjs) · [本地回归测试](scripts/tests/download.test.mjs) · [许可](LICENSE)

---
name: doc-to-docx-word
description: Convert legacy Microsoft Word .doc files to .docx on macOS by automating the installed Microsoft Word app. Use when Codex needs a formatting-preserving DOC to DOCX conversion, especially for tables/forms where textutil, pandoc, or python-docx may lose layout. Trigger on requests such as "convert this doc to docx", "old Word .doc", "preserve Word formatting", or "make a .docx from this .doc".
---

# DOC to DOCX via Word

Use Microsoft Word itself as the conversion engine. This is the preferred path for legacy binary `.doc` files with tables, forms, headers, or layout-sensitive content.

## Quick Start

Run the bundled script:

```bash
python3 /path/to/doc-to-docx-word/scripts/convert_doc_to_docx.py input.doc
```

Specify an output path when needed:

```bash
python3 /path/to/doc-to-docx-word/scripts/convert_doc_to_docx.py input.doc --output output.docx
```

Use `--force` only when replacing an existing output file is intended.

## Workflow

1. Confirm the source is a legacy `.doc`, not already `.docx`.
2. Prefer this skill over `textutil` for layout-sensitive documents. `textutil` can flatten tables into paragraphs.
3. Run `scripts/convert_doc_to_docx.py`.
4. Verify the output exists and imports with `python-docx` or another OOXML reader if further programmatic editing is needed.
5. If Word opens a permission or security prompt, ask the user to approve it in the Word UI, then rerun the script.

## Script

`scripts/convert_doc_to_docx.py`:

- Requires macOS and `/Applications/Microsoft Word.app`.
- Uses `osascript` to call Word's `open file name` and `save as ... file format format document`.
- Validates that the output is a `.docx` OOXML zip containing `word/document.xml`.
- Does not require `doc2docx`, LibreOffice, pandoc, or third-party Python packages.

## Notes

- Do not use `python-docx` to read `.doc`; it only supports `.docx`.
- Do not assume a successful process exit if no `.docx` exists. Always check the output file.
- For bulk conversion, call the script once per source file so each result can be validated independently.

#!/usr/bin/env python3
"""Convert a legacy .doc file to .docx using Microsoft Word on macOS."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path


APPLESCRIPT = r'''
on run argv
  set srcPosix to item 1 of argv
  set outPosix to item 2 of argv
  set keepOpen to item 3 of argv

  tell application id "com.microsoft.Word"
    set wasRunning to running
    activate
    open file name srcPosix

    repeat 100 times
      if (count of documents) > 0 then exit repeat
      delay 0.2
    end repeat

    if (count of documents) = 0 then error "Microsoft Word did not open a document"

    set targetDoc to active document
    save as targetDoc file name outPosix file format format document
    delay 0.5

    try
      close targetDoc saving no
    on error
      try
        close active document saving no
      end try
    end try

    if keepOpen is not "true" and wasRunning is false then
      quit
    end if
  end tell
end run
'''


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert a legacy Microsoft Word .doc file to .docx using the installed Word app."
    )
    parser.add_argument("input", type=Path, help="Path to the source .doc file")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Destination .docx path. Defaults to the input path with .docx suffix.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace the output file if it already exists.",
    )
    parser.add_argument(
        "--keep-word-open",
        action="store_true",
        help="Leave Microsoft Word open after conversion.",
    )
    return parser.parse_args()


def default_output_path(input_path: Path) -> Path:
    return input_path.with_suffix(".docx")


def validate_paths(input_path: Path, output_path: Path, force: bool) -> tuple[Path, Path]:
    input_path = input_path.expanduser().resolve()
    output_path = output_path.expanduser().resolve()

    if not input_path.exists():
        raise SystemExit(f"Input does not exist: {input_path}")
    if not input_path.is_file():
        raise SystemExit(f"Input is not a file: {input_path}")
    if input_path.suffix.lower() != ".doc":
        raise SystemExit(f"Input must be a legacy .doc file, got: {input_path.name}")
    if output_path.suffix.lower() != ".docx":
        raise SystemExit(f"Output must end with .docx, got: {output_path.name}")
    if output_path.exists() and not force:
        raise SystemExit(f"Output already exists. Use --force to replace it: {output_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    return input_path, output_path


def assert_environment() -> None:
    if sys.platform != "darwin":
        raise SystemExit("This converter requires macOS.")
    if shutil.which("osascript") is None:
        raise SystemExit("osascript was not found.")
    if not Path("/Applications/Microsoft Word.app").exists():
        raise SystemExit("Microsoft Word.app was not found in /Applications.")


def validate_docx(path: Path) -> None:
    if not path.exists():
        raise SystemExit(f"Conversion did not create output: {path}")
    if path.stat().st_size == 0:
        raise SystemExit(f"Conversion created an empty output file: {path}")

    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
    except zipfile.BadZipFile as exc:
        raise SystemExit(f"Output is not a valid .docx zip: {path}") from exc

    required = {"[Content_Types].xml", "word/document.xml"}
    missing = sorted(required - names)
    if missing:
        raise SystemExit(f"Output is missing required .docx parts: {', '.join(missing)}")


def convert(input_path: Path, output_path: Path, keep_word_open: bool) -> None:
    if output_path.exists():
        output_path.unlink()

    result = subprocess.run(
        [
            "osascript",
            "-e",
            APPLESCRIPT,
            str(input_path),
            str(output_path),
            "true" if keep_word_open else "false",
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    # Word can briefly return before the file is visible on disk.
    for _ in range(20):
        if output_path.exists() and output_path.stat().st_size > 0:
            break
        time.sleep(0.25)

    if result.returncode != 0 and not output_path.exists():
        sys.stderr.write(result.stderr)
        sys.stderr.write(result.stdout)
        raise SystemExit(result.returncode)

    validate_docx(output_path)


def main() -> None:
    args = parse_args()
    output = args.output if args.output else default_output_path(args.input)
    input_path, output_path = validate_paths(args.input, output, args.force)
    assert_environment()
    convert(input_path, output_path, args.keep_word_open)
    print(output_path)


if __name__ == "__main__":
    main()

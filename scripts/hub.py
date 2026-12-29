"""按清单管理自建 Skill。修改源码和安装需要 --apply，本机检查可联动已配置的目录。"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import unquote

import yaml

from guard import (Refusal, audit, check_remote, dependency_order, folder, git, head_on_github, inspect,
                   modules, parse_catalog, run, settings, slug)

HOME = Path(__file__).resolve().parents[1]
LOCAL_FILE = ".local/installations.json"
SKIP = {".git", ".venv", "node_modules", "_cacache", "__pycache__", "site-packages",
        ".system", ".cache", ".tmp", ".local", ".Trash", ".Trash-1000"}
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SCOPE = {"global": "通用", "project": "项目", "workbuddy": "WorkBuddy", "linked": "原项目"}
SOURCE = {"submodule": "独立仓库", "linked": "原项目导出", "local": "本仓库"}


def insist(good, message):
    if not good:
        raise Refusal(message)


def as_json(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def replace(path, data, mode=0o644):
    insist(not path.is_symlink(), f"拒绝覆盖链接 {path.name}")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data if isinstance(data, bytes) else data.encode())
    try:
        tmp.chmod(mode)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def read_catalog(root):
    return parse_catalog((root / "catalog.json").read_text())


def frontmatter(p):
    text = p.read_text(encoding="utf-8")
    match = re.match(r"\A---\n(.+?)\n---[ \t]*\n", text, re.S)
    insist(match, f"{p.parent.name} 缺少 YAML 头")
    try:
        info = yaml.safe_load(match[1])
    except yaml.YAMLError:
        raise Refusal(f"{p.parent.name} 的 YAML 格式错误") from None
    insist(isinstance(info, dict), f"{p.parent.name} 的 YAML 须为映射")
    name, desc = info.get("name"), info.get("description")
    insist(isinstance(name, str) and NAME.fullmatch(name) and name == p.parent.name and len(name) <= 64,
           f"{p.parent.name} 的目录名与 Skill 名不一致或命名无效")
    insist(isinstance(desc, str) and 0 < len(desc.strip()) <= 1024 and not re.search(r"[<>]|\[TODO:", desc),
           f"{name} 缺少可用于发现的描述")
    insist(not (info.keys() - {"name", "description", "license", "allowed-tools", "metadata"}),
           f"{name} 有不支持的 YAML 字段")
    insist(text[match.end():].strip() and "[TODO:" not in text[match.end():], f"{name} 仍是空模板")
    return info


def render_index(cat, refs):
    result = ["# Skill 目录", "", "由 `catalog.json` 生成。修改登记信息后运行 `hub index --apply`。", "",
              "| Skill | 用途 | 适用范围 | 源码 | 依赖或前提 |",
              "| --- | --- | --- | --- | --- |"]
    for key, item in cat["skills"].items():
        path = folder(key)
        src = item.get("source", "local")
        if src == "submodule":
            link = "https://github.com/" + refs[path]
        else:
            link = "./" + path + "/SKILL.md"
        cols = [f"[{key}]({link})", item["title"], SCOPE[item["scope"]], SOURCE[src], item["needs"]]
        result.append("| " + " | ".join(v.replace("|", "\\|").replace("\n", " ") for v in cols) + " |")
    return "\n".join(result) + "\n"


def registered(root, key, cat):
    insist(key in cat["skills"], f"未登记 {key}")
    p = root / folder(key)
    insist(p.resolve() == p and p.is_dir(), f"{key} 路径异常或子模块未初始化")
    insist((p / "SKILL.md").is_file() and not (p / "SKILL.md").is_symlink(), f"{key} 缺少实体入口")
    return p


def submodules(root):
    conf = root / ".gitmodules"
    return modules(conf.read_bytes()) if conf.exists() else {}


def inventory(root):
    files = git(root, "ls-files", "-z", "-c", "-o", "--exclude-standard", "--", ".", binary=True)
    # 此处核对工作树，Git 索引由 audit 另查。重命名后旧路径可能仍在索引里。
    return {p.decode() for p in files.split(b"\0") if p and os.path.lexists(root / p.decode())}


def paths(root, refs):
    for path in sorted(inventory(root)):
        if path not in refs:
            yield path
    for rel in refs:
        p = root / rel
        insist((p / ".git").exists(), f"{rel} 未初始化，请运行 git submodule update --init --recursive")
        for item in sorted(inventory(p)):
            yield f"{rel}/{item}"


def check_text(root, files, visibility, available=None):
    if available is None:
        available = files
    problems = []
    for path in sorted(files):
        file = root / path
        if not file.is_file() or file.resolve() != file:
            problems.append(f"文件缺失或是符号链接 {path}")
            continue
        data = file.read_bytes()
        problems.extend(inspect(path, data, visibility))
        if path.endswith(".mmd"):
            svg = file.with_suffix(".svg")
            digest = hashlib.sha256(data).hexdigest()
            if (svg.relative_to(root).as_posix() not in files or not svg.is_file() or svg.is_symlink()
                    or f'data-document-diagrams-source-sha256="{digest}"' not in svg.read_text()):
                problems.append(f"图表未生成或已过期 {path}")
        if path.endswith(".md"):
            fence = None
            for i, line in enumerate(data.decode(errors="replace").splitlines(), 1):
                block = re.match(r"^\s*(`{3,}|~{3,})", line)
                if block:
                    if not fence:
                        fence = block[1]
                    elif block[1].startswith(fence):
                        fence = None
                    continue
                if fence:
                    continue
                line = re.sub(r"`[^`]*`", "", line)
                for match in re.finditer(r"\[[^\]]*\]\(([^)\s]+)\)", line):
                    target = unquote(match[1].split("#")[0].strip("<>"))
                    if not target or re.match(r"^(?:https?:|mailto:)", target):
                        continue
                    resolved = (file.parent / target).resolve()
                    if (not resolved.is_relative_to(root) or
                            resolved.relative_to(root).as_posix() not in available and
                            not (resolved.is_dir() and any((root / f).is_relative_to(resolved) for f in available))):
                        problems.append(f"{path}:{i} 引用不在发布树内")
    insist(not problems, "\n".join(problems[:30]))


def local_info(root, cat, *, optional=False):
    p = root.parent / LOCAL_FILE
    insist(not p.parent.is_symlink() and not p.is_symlink(), "本机记录路径不能是链接")
    if optional and not p.exists():
        return {}
    insist(p.is_file(), "没有本机安装记录，普通检出不需要 --local")
    records = json.loads(p.read_text())
    if optional:
        return records.get(cat["repository"], {})
    insist(cat["repository"] in records, "本机没有该仓库的安装记录")
    return records[cat["repository"]]


@contextmanager
def record_installation(root, pairs):
    """串行更新并排检出的集合共用的记录。链接失败时保留原记录。"""
    path = root.parent / LOCAL_FILE
    insist(not path.parent.is_symlink() and not path.is_symlink(), "本机记录路径不能是链接")
    path.parent.mkdir(mode=0o700, exist_ok=True)
    lock = os.open(path.with_suffix(".lock"), os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        records = json.loads(path.read_text()) if path.exists() else {}
        owners = {Path(k).expanduser(): slug for slug, data in records.items() for k in data.get("links", {})}
        for dst, src, base, repo in pairs:
            insist(base.parent == root.parent, "跨库安装须共用同一份本机记录")
            insist(owners.get(dst, repo) == repo, f"入口已登记在另一集合中 {dst}")
            links = records.setdefault(repo, {}).setdefault("links", {})
            existing = {Path(k).expanduser(): v for k, v in links.items()}
            if dst in existing:
                insist((base / existing[dst]).resolve() == src, f"本机原登记与目标不一致 {dst}")
            else:
                key = "~/" + str(dst.relative_to(Path.home())) if dst.is_relative_to(Path.home()) else str(dst)
                links[key] = os.path.relpath(src, base)
        yield
        data = as_json(records)
        if not path.exists() or path.read_text() != data:
            replace(path, data, mode=0o600)
    finally:
        os.close(lock)


def linked_source(root, cat, key):
    insist(cat["skills"][key].get("source") == "linked", "该项不使用原项目导出")
    sources = local_info(root, cat).get("sources", {})
    insist(key in sources, f"{key} 未配置上游目录，无法同步")
    p = Path(sources[key]).expanduser().resolve(strict=True)
    insist(not p.is_relative_to(root) and (p / "SKILL.md").is_file(), "原项目路径有误")
    return p


def compare(root, cat, key, apply=False):
    src = linked_source(root, cat, key)
    dst = registered(root, key, cat)
    active = inventory(dst)
    original = inventory(src)
    insist(active == original, f"{key} 文件清单不同，先确认新增或移除的文件")
    changes = []
    for name in sorted(original):
        a, b = src / name, dst / name
        insist(a.resolve() == a and b.resolve() == b and a.is_file() and b.is_file(),
               f"{key} 的原项目或导出目录存在异常路径")
        data = a.read_bytes()
        errors = inspect(folder(key) + "/" + name, data, cat["visibility"])
        insist(not errors, "\n".join(errors))
        flag = a.stat().st_mode & 0o111
        if data != b.read_bytes() or bool(flag) != bool(b.stat().st_mode & 0o111):
            changes.append((b, data, 0o755 if flag else 0o644))
    if apply and changes:
        insist(not git(dst, "status", "--porcelain", "--", "."), "导出目录有未提交修改，未覆盖")
        for b, data, mode in changes:
            replace(b, data, mode)
    return [str(x[0].relative_to(root)) for x in changes]


def check_local(root, cat):
    info = local_info(root, cat)
    problems = []
    for src, rel in info["links"].items():
        actual, expected = Path(src).expanduser(), root / rel
        if not actual.is_symlink() or not actual.exists() or actual.resolve() != expected.resolve():
            problems.append("入口不匹配 " + src)
    for key, item in cat["skills"].items():
        if item.get("source") == "linked":
            if cat["visibility"] == "public" and key not in info.get("sources", {}):
                continue  # 普通用户可直接安装完整的公开导出版本。
            if compare(root, cat, key):
                problems.append(f"{key} 的导出副本需要更新")
    for raw in info.get("dependencies", []):
        if not Path(raw).expanduser().exists():
            problems.append(f"本机依赖缺失 {raw}")
    reviewed = info.get("reviewed_copies", {})
    for rel, record in reviewed.items():
        source = Path(record["source"]).expanduser()
        copy = root / rel
        insist(copy.resolve() == copy and any(copy.is_relative_to(root / folder(k)) for k in cat["skills"]),
               "手册副本不在登记的 Skill 内")
        for path, field in ((source, "source_sha256"), (copy, "copy_sha256")):
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != record[field]:
                problems.append(f"手册来源或审阅版已变化，需重新审阅 {rel}")
                break
    insist(not problems, "\n".join(problems))
    if reviewed:
        print(f"已核对 {len(reviewed)} 份手册的原件与审阅版摘要")
    for note in info.get("external_requirements", []):
        print("外部条件", note)
    print(f"已核对 {len(info['links'])} 个入口、{len(info.get('sources', {}))} 个外部源码和 "
          f"{len(info.get('dependencies', []))} 个本机依赖")


def packages_for(root, cat, keys):
    """仅允许私有集合从管理工具所在公开集合引入依赖，不从清单加载任意仓库路径。"""
    order = dependency_order(cat["skills"], keys)
    refs = [(k, dep) for k in order for dep in cat["skills"][k].get("requires_public", [])]
    if refs:
        public = read_catalog(HOME)
        insist(cat["visibility"] == "private" and public["visibility"] == "public"
               and public["repository"] != cat["repository"], "跨库依赖须指向管理工具所在的公开集合")
        shared = dependency_order(public["skills"], [dep for _, dep in refs])
        for key, dep in refs:
            if cat["skills"][key]["scope"] == "global":
                insist(public["skills"][dep]["scope"] == "global", f"{dep} 不适合全局安装")
        for dep in shared:
            yield HOME, public, dep
    for key in order:
        yield root, cat, key


def check(root, cat, local=False):
    for base, source, key in packages_for(root, cat, cat["skills"]):
        if base != root:
            frontmatter(registered(base, key, source) / "SKILL.md")
    refs = submodules(root)
    declared = {folder(k) for k, v in cat["skills"].items() if v.get("source") == "submodule"}
    insist(declared == set(refs), "子模块和清单不一致")
    for key, item in cat["skills"].items():
        p = registered(root, key, cat)
        frontmatter(p / "SKILL.md")
        if item.get("source") == "submodule":
            insist(slug(git(p, "remote", "get-url", "origin")) == refs[folder(key)], f"{key} 子模块源不符")
        meta = p / "agents/openai.yaml"
        if meta.is_file():
            try:
                insist(isinstance(yaml.safe_load(meta.read_text()), dict), f"{key} 界面元数据为空")
            except yaml.YAMLError:
                raise Refusal(f"{key} 界面元数据无效") from None
    files = set(paths(root, refs))
    expected = {folder(k) + "/SKILL.md" for k in cat["skills"]}
    insist({p for p in files if p.endswith("/SKILL.md")} == expected, "Skill 入口与登记项不一致")
    insist((root / "CATALOG.md").read_text() == render_index(cat, refs), "目录已过期，请运行 index --apply")
    check_text(root, files, cat["visibility"])
    if local:
        check_local(root, cat)
    print(f"{cat['repository']} · {len(expected)} 个入口 · {len(files)} 个文件 · 检查通过")


def scan(roots, cat, repo):
    known = {(repo / folder(key)).resolve(): key for key in cat["skills"]}
    total = 0
    errors = []
    for origin in roots:
        base = Path(origin).expanduser().absolute()
        insist(base.is_dir(), f"扫描目录不存在 {origin}")
        for directory, names, files in os.walk(base, onerror=errors.append, followlinks=False):
            parent = Path(directory)
            names[:] = sorted(n for n in names if n not in SKIP)
            entries = [parent] if "SKILL.md" in files else []
            entries += [parent / n for n in names if (parent / n).is_symlink()
                        and ((parent / n / "SKILL.md").is_file() or not (parent / n).exists())]
            for path in entries:
                label = known.get(path.resolve(), "待判归属")
                if not (path / "SKILL.md").is_file():
                    label = "失效链接"
                print(f"{label}\t{path}")
                total += 1
    insist(not errors, f"{len(errors)} 个目录无法读取，扫描不完整")
    print(f"找到 {total} 个候选入口。只读扫描不判定作者，不会自动发布。")


@contextmanager
def new_links():
    created = []

    def create(dst, src):
        dst.symlink_to(src, target_is_directory=src.is_dir())
        created.append((dst, src))
        insist(dst.is_symlink() and dst.samefile(src), "入口回读失败")

    try:
        yield create
    except BaseException:
        for dst, src in reversed(created):
            if dst.is_symlink() and dst.readlink() == src:
                dst.unlink()
        raise


def global_roots():
    return {(Path.home() / d).resolve() for d in (".codex/skills", ".agents/skills")}


def repair(root, cat, apply, only=None):
    """只补回已经登记且当前不存在的链接，保留迁移前的别名和文件入口。"""
    info = local_info(root, cat)
    selected = Path(only).expanduser().absolute() if only else None
    packages = {registered(root, k, cat): e["scope"] for k, e in cat["skills"].items()}
    upstream = {linked_source(root, cat, k) for k in info.get("sources", {})}
    todo = []
    count = 0
    for name, rel in info["links"].items():
        dst = Path(name).expanduser()
        if selected and selected != dst:
            continue
        count += 1
        insist(dst.is_absolute() and ".." not in dst.parts and ".git" not in dst.parts
               and dst.parent.is_dir() and not dst.parent.resolve().is_relative_to(root),
               f"入口父目录不存在或位置异常 {dst}")
        insist(not Path(rel).is_absolute(), "登记目标须为仓库相对路径")
        src = (root / rel).resolve()
        package = next((p for p in packages if src.is_relative_to(p)), None)
        insist(src.exists() and (package or src in upstream) and ".git" not in src.parts,
               f"恢复目标缺失或不在已登记的源码范围 {rel}")
        if dst.parent.resolve() in global_roots() and src not in upstream:
            insist(packages[package] == "global" and src == package, "不能将项目或文件入口恢复到全局")
        if dst.is_symlink() and dst.exists() and dst.samefile(src):
            continue
        insist(not os.path.lexists(dst), f"保留原有文件或链接 {dst}")
        todo.append((dst, src))
    insist(not selected or count == 1, "指定入口未登记或记录重复")
    print(f"核对 {count} 个已登记入口，缺失 {len(todo)} 个")
    for dst, src in todo:
        print(f"{'恢复' if apply else '预览'} {dst} -> {src}")
    if apply and todo:
        with new_links() as create:
            for dst, src in todo:
                create(dst, src)


def install(root, cat, key, dest, apply):
    insist(key in cat["skills"], f"未登记 {key}")
    target = Path(dest).expanduser().resolve()
    pairs, todo = [], []
    for base, source, k in packages_for(root, cat, [key]):
        insist(base.parent == root.parent, "跨库安装须将两个集合并排检出")
        if target in global_roots():
            insist(source["skills"][k]["scope"] == "global", "项目专用条目不能安装到全局入口")
        insist(not target.is_relative_to(base), "安装目录必须位于源码库外")
        src = registered(base, k, source)
        if source["skills"][k].get("source") == "linked" and (
                source["visibility"] == "private" or k in local_info(base, source, optional=True).get("sources", {})):
            src = linked_source(base, source, k)
            insist(not target.is_relative_to(src), "安装目录不能包含在上游源码内")
        frontmatter(src / "SKILL.md")
        dst = target / src.name
        insist(dst not in [pair[0] for pair in pairs], f"同名目标冲突 {dst}")
        pairs.append((dst, src, base, source["repository"]))
        if dst.is_symlink() and dst.resolve() == src:
            print(f"已安装 {dst}")
            continue
        insist(not os.path.lexists(dst), f"保留原有文件或链接 {dst}")
        todo.append((dst, src))
        print(f"{'安装' if apply else '预览'} {dst} -> {src}")

    print(f"{'登记' if apply else '将登记'} {len(pairs)} 个入口到 {root.parent / LOCAL_FILE}")
    if apply:
        with new_links() as create, record_installation(root, pairs):
            target.mkdir(parents=True, exist_ok=True)
            for dst, src in todo:
                create(dst, src)
            for dst, src, _, _ in pairs:
                insist(dst.is_symlink() and (dst / "SKILL.md").samefile(src / "SKILL.md"), "入口回读失败")


def protect(root, cat, apply):
    desired = HOME / ".githooks"
    binding = (cat["repository"], cat["visibility"], "collection")
    entries = [(root, binding)]
    for rel, repo in submodules(root).items():
        entries.append((root / rel, (repo, binding[1], "standalone")))
    for work, (repo, visibility, _) in entries:
        insist((work / ".git").exists(), "子模块没有初始化")
        insist(slug(git(work, "remote", "get-url", "origin")) == repo, "远端与登记不符")
        insist(slug(git(work, "remote", "get-url", "--push", "origin")) == repo, "写入目标与登记不符")
        names = set(git(work, "config", "--name-only", "--list").splitlines())
        config = [k + "\n" + v for k in ("core.hookspath", "skillhub.visibility", "skillhub.repository")
                  if k in names for v in git(work, "config", "--get-all", k).splitlines()]
        for line in config:
            k, _, v = line.partition("\n")
            if k.lower() == "core.hookspath":
                insist(Path(v).expanduser().resolve() == desired, "已有其他 hooksPath，请先合并")
            if k.lower() in {"skillhub.visibility", "skillhub.repository"}:
                insist(v == (visibility if k.lower().endswith("visibility") else repo), "已有不同发布绑定")
        default = Path(git(work, "rev-parse", "--absolute-git-dir")) / "hooks"
        if default.exists():
            insist(not any(os.access(p, os.X_OK) and not p.name.endswith(".sample")
                           for p in default.iterdir() if p.is_file()), "已有可执行 Git Hook，请先合并")
        print(f"{'绑定' if apply else '预览'} {repo} · {visibility}")
    if apply:
        for work, values in entries:
            for k, value in zip(("repository", "visibility", "kind"), values):
                git(work, "config", "--local", "skillhub." + k, value)
            git(work, "config", "--local", "core.hooksPath", str(desired))


def verify(root, cat):
    refs = submodules(root)
    main = cat["repository"]
    for rel, repo in [("", main), *refs.items()]:
        work = root / rel
        insist(slug(git(work, "remote", "get-url", "origin")) == repo, "检出位置与清单不符")
        check_remote(repo, cat["visibility"])
        expected = git(root, "rev-parse", "HEAD:" + rel) if rel else git(root, "rev-parse", "HEAD")
        insist(git(work, "rev-parse", "HEAD") == expected, f"{repo} 本地版本和主库指针不同")
        insist(not git(work, "status", "--porcelain"), f"{repo} 工作区有未发布的变化")
        insist(head_on_github(repo) == expected, f"{repo} 的 main 与本地版本不同")
        print(f"{repo} · {cat['visibility']} · {expected}")


def refresh_catalog(root):
    """本机显式启用的联动。只读取管理仓库的本地配置，不信任被管理的仓库。"""
    if root.parent != HOME.parent:
        return
    try:
        path = git(HOME, "config", "--local", "--default", "", "--get", "skillhub.catalogHook")
        if not path:
            return
        hook = Path(path)
        local = HOME.parent / ".local"
        insist(hook.is_absolute() and hook.is_relative_to(local) and hook.resolve() == hook
               and hook.is_file() and hook.stat().st_uid == os.getuid()
               and not hook.stat().st_mode & 0o022 and os.access(hook, os.X_OK),
               "目录更新程序须为工作区 .local 中本人拥有且其他人不可写的可执行文件")
        run(str(hook), "--no-open", cwd=HOME.parent)
    except (OSError, Refusal) as exc:
        raise Refusal(f"管理操作已完成，本机目录更新失败。请检查 skillhub.catalogHook 后重试 check --local。{exc}") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=HOME, help="所管理的集合仓库，默认为管理工具所在库")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("list")
    sub.add_parser("check").add_argument("--local", action="store_true", help="同时核对本机安装记录")
    sub.add_parser("scan").add_argument("paths", nargs="+")
    sub.add_parser("verify")
    sub.add_parser("audit")
    for op in ("index", "protect", "install", "sync", "register", "repair"):
        cmd = sub.add_parser(op)
        if op in ("install", "sync", "register"):
            cmd.add_argument("key")
        if op == "install":
            cmd.add_argument("--to", required=True, help="技能根目录，程序自动追加 Skill 名")
        if op == "repair":
            cmd.add_argument("--only", help="只核对这一条原入口路径")
        if op == "register":
            cmd.add_argument("--title", required=True)
            cmd.add_argument("--scope", choices=["global", "project", "workbuddy"], required=True)
            cmd.add_argument("--needs", required=True)
            cmd.add_argument("--requires", action="append", default=[], help="必须一起安装的同级标识，可重复")
            cmd.add_argument("--requires-public", action="append", default=[], help="私有条目依赖的公开标识，可重复")
        cmd.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    root = args.repo.expanduser().resolve()
    insist((root / ".git").exists(), "请指定集合仓库根目录")
    cat = read_catalog(root)
    action = args.action
    if action == "list":
        print(render_index(cat, submodules(root)))
    elif action == "scan":
        scan(args.paths, cat, root)
    elif action == "check":
        check(root, cat, args.local)
    elif action == "install":
        install(root, cat, args.key, args.to, args.apply)
    elif action == "repair":
        repair(root, cat, args.apply, args.only)
    elif action == "sync":
        registered(root, args.key, cat)
        diff = compare(root, cat, args.key, args.apply)
        print("已同步" if args.apply else "预览", len(diff), "个文件", *diff, sep="\n")
    elif action == "verify":
        verify(root, cat)
    elif action == "protect":
        protect(root, cat, args.apply)
    elif action == "audit":
        print(f"已检查 {audit(root, settings(root))} 个索引条目")
    elif action in ("index", "register"):
        if action == "register":
            insist(args.key not in cat["skills"], "已登记，请直接更新现有条目")
            cat["skills"][args.key] = {"title": args.title, "scope": args.scope, "needs": args.needs}
            if args.requires:
                cat["skills"][args.key]["requires"] = args.requires
            if args.requires_public:
                cat["skills"][args.key]["requires_public"] = args.requires_public
            parse_catalog(as_json(cat))
            for base, source, key in packages_for(root, cat, [args.key]):
                if base != root:
                    frontmatter(registered(base, key, source) / "SKILL.md")
            d = registered(root, args.key, cat)
            frontmatter(d / "SKILL.md")
            prefixes = tuple(folder(k) + "/" for k in cat["skills"])
            available = {f for f in paths(root, submodules(root))
                         if (f.startswith(prefixes) or not f.startswith(("skills/", "variants/")))
                         and (root / f).is_file() and (root / f).resolve() == root / f}
            own = {folder(args.key) + "/" + item for item in inventory(d)}
            insist(folder(args.key) + "/SKILL.md" in own, "入口被 Git 忽略")
            check_text(root, own, cat["visibility"], available)
        result = render_index(cat, submodules(root))
        if args.apply:
            if action == "register":
                replace(root / "catalog.json", as_json(cat))
            replace(root / "CATALOG.md", result)
        else:
            print(result)
    if ((action in ("index", "register", "sync") and args.apply)
            or (action == "check" and args.local)):
        refresh_catalog(root)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, Refusal) as exc:
        sys.exit(str(exc) if isinstance(exc, Refusal) else f"未完成，检查路径与配置格式（{type(exc).__name__}）")

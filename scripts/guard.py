"""检查 Git 将要提交或发送的实际对象。只报告文件名、规则和行号。"""
from __future__ import annotations

import argparse
from functools import lru_cache
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys


class Refusal(Exception):
    pass


def run(*args, cwd=None, timeout=45, binary=False):
    try:
        p = subprocess.run(args, cwd=cwd, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as err:
        raise Refusal(f"{args[0]} 不可用或操作超时") from err
    if p.returncode:
        # 远端错误有时含内嵌凭据或完整命令。
        raise Refusal(f"{args[0]} {args[1]} 失败（退出码 {p.returncode}）")
    return p.stdout if binary else p.stdout.decode().strip()


def git(root, *args, **kw):
    return run("git", *args, cwd=root, **kw)


def slug(url):
    match = re.fullmatch(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
                         r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?", url)
    if not match:
        raise Refusal("只接受没有内嵌凭据的 GitHub 远端")
    return match[1]


def settings(root):
    try:
        repo, visibility, kind = (git(root, "config", "--local", "--get", f"skillhub.{k}")
                                  for k in ("repository", "visibility", "kind"))
    except Refusal:
        raise Refusal("缺少本地发布绑定，请先核对 hub protect 预览，再执行 protect --apply") from None
    if (not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or visibility not in {"public", "private"}
            or kind not in {"collection", "standalone"}):
        raise Refusal("仓库的本地发布配置不完整")
    return repo, visibility, kind


@lru_cache(maxsize=None)
def check_remote(repo, visibility):
    out = run("gh", "api", "--hostname", "github.com", "repos/" + repo,
              "--jq", "[.full_name,.visibility,.archived] | @tsv")
    if out.split("\t") != [repo, visibility, "false"]:
        raise Refusal(f"{repo} 的实际所有者、可见性或归档状态与预期不一致")


def head_on_github(repo):
    return run("gh", "api", "--hostname", "github.com", "repos/" + repo + "/commits/main", "--jq", ".sha")


def folder(key):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*)?", key):
        raise Refusal("目录标识必须由小写字母、数字和单连字符组成，可带一层版本名")
    return ("variants/" if "/" in key else "skills/") + key


def dependency_order(entries, keys):
    pending, done, order = set(), set(), []

    def visit(k):
        if k in done:
            return
        if k in pending:
            raise Refusal(f"{k} 的 Skill 依赖成环")
        if k not in entries:
            raise Refusal(f"未登记的依赖 {k}")
        pending.add(k)
        entry = entries[k]
        deps = entry.get("requires", [])
        if not isinstance(deps, list) or not all(isinstance(d, str) for d in deps):
            raise Refusal(f"{k} 的 requires 须为标识列表")
        for dep in deps:
            visit(dep)
            if entry["scope"] == "global" and entries[dep]["scope"] != "global":
                raise Refusal(f"{k} 依赖的 {dep} 不适合全局安装")
        pending.remove(k)
        order.append(k)
        done.add(k)

    for key in keys:
        visit(key)
    return order


def parse_catalog(raw):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise Refusal("catalog.json 有重复键")
        return obj

    data = json.loads(raw, object_pairs_hook=unique)
    if (data["visibility"] not in {"public", "private"}
            or not re.fullmatch(r"[\w.-]+/[\w.-]+", data["repository"])
            or not isinstance(data["skills"], dict) or not data["skills"]):
        raise Refusal("目录的归属、可见性或条目有误")
    for key, entry in data["skills"].items():
        folder(key)
        if (not isinstance(entry, dict) or entry.get("scope") not in {"project", "global", "linked", "workbuddy"}
                or not all(isinstance(entry.get(k), str) and entry[k].strip() for k in ("title", "needs"))):
            raise Refusal(f"{key} 缺少用途、范围或依赖")
        if entry.get("source", "local") not in {"local", "linked", "submodule"}:
            raise Refusal(f"{key} 的来源类型无效")
        if "requires_public" in entry:
            deps = entry["requires_public"]
            if (data["visibility"] != "private" or not isinstance(deps, list)
                    or not all(isinstance(dep, str) for dep in deps)):
                raise Refusal(f"{key} 的 requires_public 只能用于私有集合，须为公开标识列表")
            for dep in deps:
                folder(dep)
    dependency_order(data["skills"], data["skills"])
    return data


BAD_COMPONENTS = {".local", ".ssh", ".aws", ".venv", ".cache", ".git", "node_modules",
                  "_cacache", "__pycache__", "local-sources", "sessions", ".ds_store"}
BAD_NAME = re.compile(r"(^\.env(?:\.|$)|\.local\.|^id_(?:rsa|ed25519)|^authorized_keys|^known_hosts|"
                      r"^credentials(?:\.|$)|^auth\.json$|\.(?:pem|key|p12|pfx|b64|log|jsonl|db|sqlite\d*|"
                      r"pdf|docx?|xlsx?|zip|tar|gz|bak|pyc|csv|tsv)$)", re.I)
RULES = {
    "密钥块": r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----",
    "访问令牌": r"(?<![\w-])(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,}|"
                r"sk-(?:proj-)?[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16}|xox[baprs]-[\w-]{16,})",
    "带认证的 URL": r"(?i)(?:https?|ssh|sftp)://[^\s/@]+:[^\s/@]+@",
    "公钥正文": r"\b(?:ssh-(?:rsa|ed25519)|ecdsa-sha2-[\w-]+)\s+[A-Za-z0-9+/]{36,}",
    "认证头": r"(?i)\b(?:Bearer|Basic)\s+[A-Za-z0-9._+=/-]{14,}",
    "命令行口令": r"\bipmitool\b.*(?:\s|[\"'])-P(?:\s|[\"'])|\bsshpass\s+-p\b",
    "疑似明文配置": r"""(?ix)(?:^|[\s{,"'])[\w-]*(?:password|passwd|passphrase|api[_-]?key|access[_-]?key|
                     private[_-]?key|secret|secret[_-]?key|token|pwd|_pass)["']?\s*[:=]\s*
                     (?:["'][^"'$<>{}\s]{4,}["']|[A-Za-z0-9_+/!@=-]{6,}(?=\s|[,;}\]]|$))""",
    "个人绝对路径": r"(?:[/]Users/[^/\s*<]+/|[a-zA-Z]:\\Users\\[^\\\s<]+\\)",
}
PUBLIC_RULES = {
    "内网地址": r"(?<![\d.])(?:10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])|192\.168)\.\d{1,3}\.\d{1,3}(?![\d.])",
    "实际邮箱": r"(?i)\b[\w.+-]+@(?!example\.(?:org|com|net)\b|users\.noreply\.github\.com)[\w.-]+\.[a-z]{2,}\b",
    "个人实例标识": r"(?i)\b[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\b",
}
COMPILED = {label: re.compile(regex) for label, regex in {**RULES, **PUBLIC_RULES}.items()}


def inspect(path, data, visibility):
    p = PurePosixPath(path)
    if (p.is_absolute() or ".." in p.parts or set(path.lower().split("/")) & BAD_COMPONENTS
            or BAD_NAME.search(p.name) or any(ord(c) < 32 for c in path)):
        return [f"{path!r} 禁止发布的文件类型或路径"]
    if len(data) > 2_000_000 or b"\0" in data:
        return [f"{path} 非文本或超出自动检查范围"]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return [f"{path} 无法作为 UTF-8 检查"]
    messages = []
    for i, line in enumerate(text.splitlines(), 1):
        for label, pat in COMPILED.items():
            if visibility == "private" and label in PUBLIC_RULES:
                continue
            if pat.search(line):
                messages.append(f"{path}:{i} {label}")
    return messages


def tree(root, rev=None):
    cmd = ("ls-tree", "-rz", rev) if rev else ("ls-files", "-s", "-z")
    result = {}
    for item in git(root, *cmd, binary=True).split(b"\0"):
        if not item:
            continue
        meta, path = item.split(b"\t", 1)
        mode, b, c = meta.decode().split()
        if not rev and c != "0":
            raise Refusal("索引包含未解决的冲突")
        result[path.decode()] = (mode, c if rev else b)
    return result


@lru_cache(maxsize=512)
def blob(root, oid):
    return git(root, "cat-file", "blob", oid, binary=True)


def modules(data):
    """只解析项目使用的 path 和 url，不允许额外的 Git 指令。"""
    from configparser import RawConfigParser
    cfg = RawConfigParser(interpolation=None, strict=True)
    cfg.read_string(data.decode())
    result = {}
    for section in cfg.sections():
        row = cfg[section]
        p = row["path"]
        if (section != 'submodule "' + p + '"' or set(row) != {"path", "url"} or p in result):
            raise Refusal("子模块定义包含未认可的配置或重复路径")
        result[p] = slug(row["url"])
    return result


def audit(root, binding, rev=None, online=False):
    repo, visibility, kind = binding
    files = tree(root, rev)
    violations = []
    if rev:
        message = git(root, "cat-file", "commit", rev, binary=True).partition(b"\n\n")[2]
        violations.extend(inspect(f"提交说明-{rev[:12]}", message, visibility))
    else:
        # 即便使用 git add -f，也不能把本机保留项带入发布索引。
        ignored = git(root, "ls-files", "-ci", "-z", "--exclude-standard", binary=True)
        if ignored:
            violations.append("索引含被忽略的本机文件，请核对 git ls-files -ci --exclude-standard")
    declared = {}
    if kind == "collection":
        if "catalog.json" not in files:
            raise Refusal("缺少已暂存的 catalog.json")
        cat = parse_catalog(blob(root, files["catalog.json"][1]))
        if (cat["repository"], cat["visibility"]) != (repo, visibility):
            raise Refusal("索引中的归属或可见性与本地绑定不符")
        declared = {folder(k): e for k, e in cat["skills"].items()}
        for p, entry in declared.items():
            if entry.get("source") == "submodule":
                if files.get(p, ("",))[0] != "160000":
                    violations.append(p + " 尚未固定子模块提交")
            elif p + "/SKILL.md" not in files:
                violations.append(p + " 缺少入口")
    elif "SKILL.md" not in files:
        raise Refusal("独立仓库缺少入口")
    gitlinks = {path for path, (mode, _) in files.items() if mode == "160000"}
    refs = modules(blob(root, files[".gitmodules"][1])) if ".gitmodules" in files else {}
    if set(refs) != gitlinks:
        violations.append("子模块声明与实际 Git 指针不符")
    for path, (mode, oid) in files.items():
        if mode == "160000":
            other = refs.get(path, "")
            if (declared.get(path, {}).get("source") != "submodule"
                    or other.split("/")[0] != repo.split("/")[0]):
                violations.append(path + " 子模块来源不在本仓库所有者名下或未登记")
            elif online:
                check_remote(other, visibility)
                found = run("gh", "api", "--hostname", "github.com", f"repos/{other}/commits/{oid}", "--jq", ".sha")
                if found != oid:
                    raise Refusal(path + " 远端缺少所引用提交")
            continue
        if mode not in {"100644", "100755"}:
            violations.append(path + " 仅允许普通文件，安装链接必须留在仓库外")
            continue
        if kind == "collection":
            package = any(path.startswith(p + "/") for p in declared)
            infra = path in {".gitignore", ".gitmodules", ".python-version", "README.md", "AGENTS.md",
                             "catalog.json", "CATALOG.md", "hub", "uv.lock", "pyproject.toml"}
            if not (package or infra or path.startswith(("scripts/", "docs/", "tests/", ".githooks/"))):
                violations.append(path + " 未登记的内容")
        violations.extend(inspect(path, blob(root, oid), visibility))
    if violations:
        raise Refusal("\n".join(violations[:30]))
    return len(files)


def published_tag(root, repo, visibility, oid):
    """独立仓库可标记已发布的 main 提交，无需为打版本标签绕过检查。"""
    kind = git(root, "cat-file", "-t", oid)
    if kind == "tag":
        raw = git(root, "cat-file", "tag", oid, binary=True)
        header, _, body = raw.partition(b"\n\n")
        if b"type commit" not in header.splitlines():
            raise Refusal("只允许直接指向提交的版本标签")
        issues = inspect("标签说明", body, visibility)
        if issues:
            raise Refusal("\n".join(issues[:30]))
    elif kind != "commit":
        raise Refusal("标签目标必须是提交")
    target = git(root, "rev-parse", oid + "^{commit}")
    git(root, "merge-base", "--is-ancestor", target, head_on_github(repo))


def push(root, binding, remote_url, lines):
    repo, visibility, kind = binding
    if slug(remote_url) != repo:
        raise Refusal("推送地址与本地仓库绑定不符")
    check_remote(repo, visibility)
    seen = set()
    for line in lines:
        src, new, dst, old = line.split()
        if not all(re.fullmatch(r"[a-f0-9]{40}", oid) for oid in (new, old)):
            raise Refusal("提交标识无效")
        if src != dst or new == "0" * 40 or inspect("引用名称", dst.encode(), visibility):
            raise Refusal("不接受引用改名、删除或敏感名称")
        if kind == "standalone" and dst.startswith("refs/tags/") and old == "0" * 40:
            published_tag(root, repo, visibility, new)
            continue
        if kind == "collection" and dst != "refs/heads/main":
            raise Refusal("集合仓库只发送当前 main 分支")
        if not dst.startswith("refs/heads/") or new != git(root, "rev-parse", "HEAD"):
            raise Refusal("只能发送当前分支，不能改写标签")
        if dst != "refs/heads/main" and old == "0" * 40:
            old = head_on_github(repo)
        elif old != "0" * 40:
            git(root, "merge-base", "--is-ancestor", old, new)
        revisions = git(root, "rev-list", new if old == "0" * 40 else old + ".." + new).splitlines()
        for rev in revisions:
            if rev not in seen:
                audit(root, binding, rev, online=True)
                seen.add(rev)
    return len(seen)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("event", choices=["pre-commit", "commit-msg", "pre-push"])
    parser.add_argument("remote", nargs="?")
    parser.add_argument("url", nargs="?")
    args = parser.parse_args()
    root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel"))
    config = settings(root)
    if args.event == "pre-commit":
        print(f"已检查 {audit(root, config)} 个索引条目")
    elif args.event == "commit-msg":
        problems = inspect("提交说明", Path(args.remote).read_bytes(), config[1])
        if problems:
            raise Refusal("\n".join(problems[:30]))
    else:
        print(f"已检查 {push(root, config, args.url, sys.stdin)} 个待发送提交")


if __name__ == "__main__":
    try:
        main()
    except (Refusal, OSError, ValueError, TypeError, KeyError) as exc:
        sys.exit("发布检查未通过\n" + (str(exc) if isinstance(exc, Refusal) else "配置或 Git 对象不可读"))

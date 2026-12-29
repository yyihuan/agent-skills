"""隔离的安装、目录和 Git 发布边界测试，不访问 GitHub。"""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import guard
import hub


class LocalCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="skill hub ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / "collection"
        self.root.mkdir()
        self.config = ("sample/skills", "private", "collection")
        self.cat = {"repository": self.config[0], "visibility": self.config[1], "skills": {}}
        self.write_skill("writer", ["reference"])
        self.write_skill("reference")
        self.save_catalog()
        self.url = "https://github.com/sample/skills.git"
        self.git("init", "-b", "main")
        self.git("config", "user.name", "test")
        self.git("config", "user.email", "unit@example.org")
        self.git("remote", "add", "origin", self.url)
        self.git("add", ".")
        self.git("commit", "-m", "Test fixture")
        self.destination = self.base / "空 目录"

    def git(self, *args):
        return guard.git(self.root, *args)

    def write_skill(self, name, requires=None):
        path = self.root / guard.folder(name)
        path.mkdir(parents=True)
        (path / "SKILL.md").write_text(f"---\nname: {path.name}\ndescription: 使用示例\n---\n\n# 入口\n")
        self.cat["skills"][name] = dict(title="用途", scope="project", needs="Python", requires=requires or [])
        return path

    def save_catalog(self):
        (self.root / "catalog.json").write_text(hub.as_json(self.cat))
        (self.root / "CATALOG.md").write_text(hub.render_index(self.cat, {}))

    def install(self, apply=True):
        with contextlib.redirect_stdout(io.StringIO()):
            hub.install(self.root, self.cat, "writer", self.destination, apply)

    def test_preview_idempotent_dependencies(self):
        self.install(False)
        self.assertFalse(self.destination.exists())
        self.install()
        self.install()
        for name in ("writer", "reference"):
            p = self.destination / name
            self.assertTrue(p.is_symlink())
            self.assertTrue((p / "SKILL.md").samefile(self.root / "skills" / name / "SKILL.md"))

    def test_destination_conflict_has_no_partial_effect(self):
        target = self.destination / "writer"
        target.mkdir(parents=True)
        marker = target / "saved"
        marker.write_text("unchanged")
        with self.assertRaises(guard.Refusal):
            self.install()
        self.assertFalse((self.destination / "reference").exists())
        self.assertEqual(marker.read_text(), "unchanged")

    def test_dangling_link_not_overwritten(self):
        self.destination.mkdir()
        target = self.destination / "writer"
        target.symlink_to("missing")
        with self.assertRaises(guard.Refusal):
            self.install()
        self.assertEqual(target.readlink(), Path("missing"))

    def test_cycle_installs_nothing(self):
        self.cat["skills"]["reference"]["requires"] = ["writer"]
        with self.assertRaises(guard.Refusal):
            self.install()
        self.assertFalse(self.destination.exists())

    def test_scope_is_enforced(self):
        with patch.object(Path, "home", return_value=self.base):
            self.destination = self.base / ".agents/skills"
            with self.assertRaises(guard.Refusal):
                self.install()
        self.assertFalse(self.destination.exists())

    def test_install_rolls_back_created_links(self):
        symlink_to = Path.symlink_to
        target = self.destination / "writer"

        def operation(p, *args, **kwargs):
            if p == target:
                raise OSError("simulated concurrent change")
            symlink_to(p, *args, **kwargs)
        with patch.object(Path, "symlink_to", operation), self.assertRaises(OSError):
            self.install()
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_reject_unregistered_and_stale_entries(self):
        with contextlib.redirect_stdout(io.StringIO()):
            hub.check(self.root, self.cat)
        self.write_skill("new")
        with self.assertRaises(guard.Refusal):
            hub.check(self.root, hub.read_catalog(self.root))
        with self.assertRaises(guard.Refusal):
            hub.check(self.root, self.cat)
        self.git("add", "skills/new")
        with self.assertRaises(guard.Refusal):
            guard.audit(self.root, self.config)

    def test_reject_missing_asset(self):
        p = self.root / "skills/reference/SKILL.md"
        p.write_text(p.read_text() + "[检查](assets/missing.txt)\n")
        with self.assertRaises(guard.Refusal):
            hub.check(self.root, self.cat)

    def test_unapproved_directory_and_symlink(self):
        for name in ("../folder", "valid/../../escape", "/tmp", "invalid.name", "x//y"):
            with self.assertRaises(guard.Refusal):
                guard.folder(name)
        alias = self.root / "skills/alias"
        alias.symlink_to(self.root / "skills/reference")
        self.cat["skills"]["alias"] = dict(self.cat["skills"]["writer"])
        with self.assertRaises(guard.Refusal):
            hub.registered(self.root, "alias", self.cat)

    def test_linked_source_cannot_clobber_dirty_copy(self):
        src = self.base / "upstream"
        src.mkdir()
        guard.git(src, "init", "-b", "main")
        target = self.root / "skills/writer/SKILL.md"
        (src / "SKILL.md").write_text(target.read_text() + "\n新版本\n")
        self.cat["skills"]["writer"]["source"] = "linked"
        config = self.base / hub.LOCAL_FILE
        config.parent.mkdir()
        config.write_text(json.dumps({self.config[0]: {"sources": {"writer": str(src)}}}))
        before = target.read_text()
        self.assertEqual(hub.compare(self.root, self.cat, "writer"), ["skills/writer/SKILL.md"])
        self.assertEqual(target.read_text(), before)
        hub.compare(self.root, self.cat, "writer", True)
        self.assertEqual(target.read_bytes(), (src / "SKILL.md").read_bytes())
        target.write_text("保留本地修改")
        with self.assertRaises(guard.Refusal):
            hub.compare(self.root, self.cat, "writer", True)
        self.assertEqual(target.read_text(), "保留本地修改")

    def test_protected_real_git_commit_inspects_index(self):
        with contextlib.redirect_stdout(io.StringIO()):
            hub.protect(self.root, self.cat, True)
            hub.protect(self.root, self.cat, True)
        self.assertEqual(guard.settings(self.root), self.config)
        self.assertGreater(guard.audit(self.root, self.config), 0)
        path = self.root / "skills/writer/instructions.md"
        marker = "example" + "Value888"
        path.write_text("pass" + "word = " + marker)
        self.git("add", ".")
        path.write_text("文件已修正，但索引尚未更新")
        result = subprocess.run(["git", "commit", "-m", "refused"], cwd=self.root,
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("疑似明文配置", result.stderr)
        self.assertNotIn(marker, result.stderr)
        self.git("add", ".")
        self.git("commit", "-m", "approved fixture")

    def test_existing_hook_is_preserved(self):
        other = self.base / "hooks"
        self.git("config", "core.hooksPath", str(other))
        with self.assertRaises(guard.Refusal):
            hub.protect(self.root, self.cat, True)
        self.assertEqual(self.git("config", "--get", "core.hooksPath"), str(other))

    def test_private_tree_does_not_become_public(self):
        with self.assertRaises(guard.Refusal):
            guard.audit(self.root, (self.config[0], "public", "collection"))
        with patch.object(guard, "check_remote") as visit, self.assertRaises(guard.Refusal):
            guard.push(self.root, self.config, "https://github.com/sample/wrong.git", [])
        visit.assert_not_called()
        with patch.object(guard, "run", return_value=self.config[0] + "\tpublic\tfalse"):
            guard.check_remote.cache_clear()
            with self.assertRaises(guard.Refusal):
                guard.push(self.root, self.config, self.url, [])
            guard.check_remote.cache_clear()

    def test_pre_push_inspects_intermediate_commits(self):
        old = self.git("rev-parse", "HEAD")
        path = self.root / "skills/writer/transient.log"
        path.write_text("不应上传")
        self.git("add", "-f", str(path))
        self.git("commit", "-m", "intermediate")
        self.git("rm", str(path))
        self.git("commit", "-m", "remove")
        new = self.git("rev-parse", "HEAD")
        self.assertGreater(guard.audit(self.root, self.config, "HEAD"), 0)
        with patch.object(guard, "check_remote"), self.assertRaises(guard.Refusal):
            guard.push(self.root, self.config, self.url, [f"refs/heads/main {new} refs/heads/main {old}"])

    def test_commit_message_is_checked_without_echoing_value(self):
        with contextlib.redirect_stdout(io.StringIO()):
            hub.protect(self.root, self.cat, True)
        marker = "example" + "Value888"
        result = subprocess.run(["git", "commit", "--allow-empty", "-m", "title", "-m",
                                 "pass" + "word = " + marker],
                                cwd=self.root, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("提交说明", result.stderr)
        self.assertNotIn(marker, result.stderr)

    def test_message_in_intermediate_commit_blocks_new_and_incremental_push(self):
        marker = "example" + "Value888"
        for visibility in ("public", "private"):
            self.cat["visibility"] = visibility
            self.save_catalog()
            config = (self.config[0], visibility, self.config[2])
            self.git("checkout", "--orphan", "fresh-" + visibility)
            self.git("add", ".")
            self.git("commit", "-m", "start")
            old = self.git("rev-parse", "HEAD")
            self.git("commit", "--allow-empty", "-m", "title", "-m", "pass" + "word = " + marker)
            self.git("commit", "--allow-empty", "-m", "clean")
            new = self.git("rev-parse", "HEAD")
            for start in ("0" * 40, old):
                with patch.object(guard, "check_remote"), self.assertRaises(guard.Refusal) as err:
                    guard.push(self.root, config, self.url, [f"refs/heads/main {new} refs/heads/main {start}"])
                self.assertIn("提交说明", str(err.exception))
                self.assertNotIn(marker, str(err.exception))

    def test_local_records_preserve_other_repos_and_detect_removed_links(self):
        file = self.base / hub.LOCAL_FILE
        self.install(False)
        self.assertFalse(file.exists())
        self.install()
        records = json.loads(file.read_text())
        self.assertEqual(len(records[self.config[0]]["links"]), 2)
        del records[self.config[0]]["links"][str(self.destination / "writer")]
        records["other/repo"] = {"links": {"earlier": "skills/example"}}
        file.write_text(hub.as_json(records))
        self.install()
        self.assertEqual(json.loads(file.read_text())["other/repo"], records["other/repo"])
        (self.destination / "writer").unlink()
        with self.assertRaisesRegex(guard.Refusal, "入口不匹配"):
            hub.check_local(self.root, self.cat)
        self.install()
        with contextlib.redirect_stdout(io.StringIO()):
            hub.check_local(self.root, self.cat)
        self.assertEqual(file.stat().st_mode & 0o077, 0)

    def test_local_record_write_failure_rolls_back_new_links(self):
        with patch.object(hub, "replace", side_effect=OSError), self.assertRaises(OSError):
            self.install()
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_scope_and_cycle_fail_before_audit_or_check(self):
        for key, change in (("writer", {"scope": "global"}), ("reference", {"requires": ["writer"]})):
            item = self.cat["skills"][key]
            before = item.copy()
            item.update(change)
            self.save_catalog()
            self.git("add", ".")
            with self.assertRaises(guard.Refusal):
                hub.check(self.root, self.cat)
            with self.assertRaises(guard.Refusal):
                guard.audit(self.root, self.config)
            self.cat["skills"][key] = before

    def test_register_checks_sibling_links_and_dependencies(self):
        file = self.write_skill("task") / "SKILL.md"
        before = file.read_text()
        argv = ["hub", "--repo", str(self.root), "register", "task", "--title", "示例",
                "--scope", "project", "--needs", "Python", "--requires", "reference"]
        for link in ("../missing/SKILL.md", "../../../outside.md"):
            file.write_text(before + "[引用](" + link + ")\n")
            with patch.object(sys, "argv", argv), self.assertRaises(guard.Refusal):
                hub.main()
        file.write_text(before + "[引用](../reference/SKILL.md)\n")
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
            hub.main()
            self.assertNotIn("task", hub.read_catalog(self.root)["skills"])
            argv.append("--apply")
            hub.main()
            actual = hub.read_catalog(self.root)
            self.assertEqual(actual["skills"]["task"]["requires"], ["reference"])
            hub.check(self.root, actual)
            hub.install(self.root, actual, "task", self.destination, True)
        self.assertTrue((self.destination / "reference/SKILL.md").is_file())

    def test_ignored_file_cannot_be_force_added(self):
        (self.root / ".gitignore").write_text("one-off.sh\n")
        path = self.root / "skills/writer/one-off.sh"
        path.write_text("echo test")
        self.git("add", "-f", str(path))
        with self.assertRaisesRegex(guard.Refusal, "被忽略"):
            guard.audit(self.root, self.config)


class ContentCase(unittest.TestCase):
    def test_block_credentials_even_in_private(self):
        markers = ["gh" + "p_" + "a" * 36, "ssh-" + "ed25519 " + "Z" * 44,
                   "ipmi" + "tool -P " + "sensitive", "author" + "ization: Bear" + "er " + "a" * 25,
                   "https" + "://user:pw" + "@example.org"]
        for marker in markers:
            errors = guard.inspect("test.md", marker.encode(), "private")
            self.assertTrue(errors)
            self.assertNotIn(marker, str(errors))

    def test_scoped_network_data(self):
        host = ".".join(["192", "168", "3", "4"]).encode()
        self.assertTrue(guard.inspect("test.md", host, "public"))
        self.assertFalse(guard.inspect("test.md", host, "private"))
        for name in ("account.pem", "cache.bin", "references/local-sources/x", ".env", ".local/x"):
            data = b"\x00" if name.endswith(".bin") else b"sample"
            self.assertTrue(guard.inspect(name, data, "private"))


if __name__ == "__main__":
    unittest.main()

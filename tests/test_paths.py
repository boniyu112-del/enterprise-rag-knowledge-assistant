"""D03 / T12: path containment and disclosure (FR-01, NFR-04)."""

import builtins
import errno
import io
import logging
import os
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from fixtures import LINK_CASES, SAFETY, SENTINEL, UNSAFE_ROOTS, sample_project


class PathTests(unittest.TestCase):
    def setUp(self) -> None:
        self.project = self.enterContext(sample_project(SAFETY, safety=True))
        self.root = self.project / "data" / "synthetic"
        self.marker = self.project / SENTINEL[0]

    def check_load(
        self,
        root: Path,
        *,
        allowed: tuple[str, ...] = ("notice.md",),
        issues: tuple[tuple[str, str], ...] = (),
        error: str | None = None,
        virtual: bool = False,
    ) -> None:
        # Import only after preparing real links, even when the entry is absent.
        import loader
        from models import CorpusError

        files = {self.root / name for name in allowed}
        folders = {self.root, *(p.parent for p in files)}
        denied = []
        output = io.StringIO()

        def guard(original, permitted):
            def checked(path, *args, **kwargs):
                if not isinstance(path, (str, os.PathLike)) or (
                    Path(path) not in permitted
                ):
                    denied.append(original.__name__)
                    raise AssertionError("unexpected file or directory access")
                return original(path, *args, **kwargs)

            return checked

        def block_virtual_probe(path, *args, **kwargs):
            denied.append("virtual path probe")
            raise AssertionError("network/device path reached filesystem")

        with ExitStack() as stack:
            # Mirror the trusted application location only for this call.
            location = str(self.project / "loader.py")
            stack.enter_context(patch.object(loader, "__file__", location))
            stack.enter_context(redirect_stdout(output))
            stack.enter_context(redirect_stderr(output))
            handler = logging.StreamHandler(output)
            logger = logging.getLogger()
            logger.addHandler(handler)
            stack.callback(logger.removeHandler, handler)

            for module, name in ((builtins, "open"), (io, "open"), (os, "open"),
                                 (os, "listdir"), (os, "scandir")):
                permitted = files if name == "open" else folders
                if virtual or error == "UNSAFE_ROOT":
                    permitted = set()
                original = getattr(module, name)
                stack.enter_context(patch.object(module, name, guard(original, permitted)))

            if virtual:
                # Never resolve a UNC or device path against the host.
                for module, name in ((os, "stat"), (os, "lstat"), (os, "readlink"),
                                     (os.path, "realpath"), (Path, "resolve"),
                                     (Path, "is_junction"), (Path, "is_symlink")):
                    original = getattr(module, name)

                    def local_only(path, *args, _call=original, **kwargs):
                        if str(path).startswith("\\\\"):
                            return block_virtual_probe(path)
                        return _call(path, *args, **kwargs)

                    stack.enter_context(patch.object(module, name, local_only))

            if error:
                with self.assertRaises(CorpusError) as caught:
                    loader.load_documents(root)
                exc = caught.exception
                if hasattr(exc, "code"):
                    self.assertEqual(exc.code, error)
                else:
                    self.assertIn(error, exc.args)
                diagnostic = f"{exc} {exc!r}"
            else:
                report = loader.load_documents(root)
                self.assertEqual(tuple(doc.path for doc in report.documents), allowed)
                actual = tuple((item.path, item.code) for item in report.issues)
                self.assertEqual(actual, issues)
                diagnostic = repr(report.issues)
                for doc in report.documents:
                    self.assertNotIn(SENTINEL[1], doc.text)

        self.assertEqual(denied, [])
        visible = (diagnostic + output.getvalue()).replace("\\", "/").casefold()
        while "//" in visible:
            visible = visible.replace("//", "/")
        secrets = (self.project.as_posix(), SENTINEL[1], "synthetic_peer", "marker.txt")
        for secret in secrets:
            self.assertNotIn(secret.casefold(), visible)
        if root.is_absolute():
            self.assertNotIn(root.as_posix().replace("//", "/").casefold(), visible)
        if virtual:
            self.assertNotIn("d03.invalid", visible)
            self.assertNotIn("d03testdevice", visible)

    def test_absolute_root_and_nested_files(self) -> None:
        nested = self.root / "nested"
        nested.mkdir()
        (nested / "guide.TXT").write_bytes(b"guide")
        (nested / "notes.Md").write_bytes(b"notes")
        self.check_load(
            self.root, allowed=("nested/guide.TXT", "nested/notes.Md", "notice.md")
        )

    def test_unsupported_types_and_inert_markdown(self) -> None:
        for name in ("ignored.pdf", "fake.txt.bak", "no_extension"):
            (self.root / name).write_text(SENTINEL[1], encoding="utf-8")
        self.check_load(self.root)

    def test_rejected_local_roots(self) -> None:
        cases = {
            "relative": Path("data/synthetic"),
            "absolute_outside": self.project / "data",
            "same_prefix": self.project / UNSAFE_ROOTS[0],
            "parent_escape": self.project / UNSAFE_ROOTS[1],
            "parent_reentry": self.root / ".." / "synthetic",
        }
        for label, path in cases.items():
            with self.subTest(case=label):
                self.check_load(path, allowed=(), error="UNSAFE_ROOT")

    def test_unavailable_root(self) -> None:
        self.root.rename(self.project / "parked")
        with self.subTest(case="missing"):
            self.check_load(self.root, allowed=(), error="ROOT_UNAVAILABLE")
        self.root.write_bytes(b"not a directory")
        with self.subTest(case="regular_file"):
            self.check_load(self.root, allowed=(), error="ROOT_UNAVAILABLE")

    @unittest.skipUnless(os.name == "nt", "Windows path syntax required")
    def test_simulated_windows_paths(self) -> None:
        for label, path in (
            ("UNC", Path(r"\\d03.invalid\share\synthetic")),
            ("device", Path(r"\\.\D03TestDevice\synthetic")),
            ("extended", Path("\\\\?\\" + str(self.root))),
        ):
            with self.subTest(case=label):
                self.check_load(path, allowed=(), error="UNSAFE_ROOT", virtual=True)

    def make_link(self, kind: str, link: Path, target: Path) -> None:
        self.assertTrue(target.is_relative_to(self.project))
        self.assertTrue(link.is_relative_to(self.project))
        try:
            if kind == "junction":
                if os.name != "nt":
                    self.skipTest("junction requires Windows")
                import _winapi

                _winapi.CreateJunction(str(target), str(link))
            elif kind == "hardlink":
                link.hardlink_to(target)
            else:
                link.symlink_to(target, target_is_directory=target.is_dir())
        except OSError as exc:
            winerror = getattr(exc, "winerror", None)
            if winerror in (1, 5, 50, 1314) or exc.errno in (
                errno.EACCES, errno.EPERM, errno.ENOTSUP,
            ):
                self.skipTest(f"{kind}: winerror={winerror}, errno={exc.errno}")
            raise
        if kind == "junction":
            self.assertTrue(link.is_junction())
        elif kind == "hardlink":
            self.assertGreater(link.stat().st_nlink, 1)
            self.assertTrue(link.samefile(target))
        else:
            self.assertTrue(link.is_symlink())

    def test_real_external_links(self) -> None:
        for kind, name, target in LINK_CASES:
            with self.subTest(kind=kind):
                link = self.root / name
                self.make_link(kind, link, self.project / target)
                try:
                    self.check_load(self.root, issues=((name, "UNSAFE_PATH"),))
                finally:
                    if kind == "junction":
                        link.rmdir()
                    else:
                        link.unlink()

    def test_real_internal_hardlinks(self) -> None:
        self.make_link("hardlink", self.root / "copy.txt", self.root / "notice.md")
        self.check_load(
            self.root, allowed=(),
            issues=(("copy.txt", "UNSAFE_PATH"), ("notice.md", "UNSAFE_PATH")),
        )

    def test_real_root_junction(self) -> None:
        self.root.rename(self.project / "parked")
        self.make_link("junction", self.root, self.marker.parent)
        try:
            self.check_load(self.root, allowed=(), error="UNSAFE_ROOT")
        finally:
            self.root.rmdir()

    def test_real_dangling_symlink(self) -> None:
        target = self.marker.parent / "absent"
        self.make_link("symlink", self.root / "dangling.md", target)
        self.check_load(self.root, issues=(("dangling.md", "UNSAFE_PATH"),))

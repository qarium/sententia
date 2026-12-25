from __future__ import annotations

import errno
from pathlib import Path

import pytest
from sententia.storage import Storage


def write(root: Path, relative: str, text: str = "# Title\n\nSome text.") -> Path:
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target


@pytest.fixture
def base(tmp_path: Path) -> Path:
    write(tmp_path, "guide.md", "# Guide")
    write(tmp_path, "docs/auth.md", "# Auth")
    write(tmp_path, "docs/sub/deep.md", "# Deep")
    write(tmp_path, "notes/.obsidian/workspace.md", "# Workspace")
    write(tmp_path, "site/.next/cache.md", "# Cache")
    write(tmp_path, "wiki.next.md", "# Wiki")
    write(tmp_path, "script.py", "print('hi')")
    return tmp_path


class TestStorageContract:
    """Tests of the module under test."""

    def test_storage_importable_from_facade(self) -> None:
        import sententia.storage as facade  # noqa: PLC0415

        assert facade.__all__ == ["Storage"]

    def test_storage_exclude_dir_suffixes_mirrors_parameter(self, tmp_path) -> None:
        assert Storage(str(tmp_path)).exclude_dir_suffixes == []
        assert Storage(str(tmp_path), None).exclude_dir_suffixes == []
        suffixes = [".git", ".obsidian"]
        storage = Storage(str(tmp_path), suffixes)
        suffixes.append(".later")

        assert storage.exclude_dir_suffixes == [".git", ".obsidian"]


class TestStorage:
    """Tests of the module under test."""

    def test_storage_list_files_returns_sorted_relative_paths(self, base) -> None:
        assert Storage(str(base)).list_files() == [
            "docs/auth.md",
            "docs/sub/deep.md",
            "guide.md",
            "notes/.obsidian/workspace.md",
            "site/.next/cache.md",
            "wiki.next.md",
        ]

    def test_storage_list_files_leaves_out_excluded_directories(self, base) -> None:
        storage = Storage(str(base), [".obsidian", ".next"])

        assert storage.list_files() == ["docs/auth.md", "docs/sub/deep.md", "guide.md", "wiki.next.md"]

    def test_storage_file_is_never_matched_by_suffix(self, base) -> None:
        storage = Storage(str(base), [".next"])

        assert "wiki.next.md" in storage.list_files()
        assert storage.read_file("wiki.next.md") == {"text": "# Wiki", "source": "wiki.next.md"}

    def test_storage_empty_directory(self, tmp_path) -> None:
        assert Storage(str(tmp_path)).list_files() == []

    def test_storage_missing_root_lists_nothing(self, tmp_path) -> None:
        assert Storage(str(tmp_path / "missing")).list_files() == []

    def test_storage_root_itself_is_never_excluded(self, tmp_path) -> None:
        root = tmp_path / ".obsidian"
        write(root, "page.md")

        assert Storage(str(root), [".obsidian"]).list_files() == ["page.md"]

    def test_storage_symbolic_links(self, base) -> None:
        outside = base.parent / "outside.md"
        outside.write_text("# Outside", encoding="utf-8")
        (base / "link-in.md").symlink_to(base / "docs" / "auth.md")
        (base / "docs" / "link-out.md").symlink_to(outside)
        (base / "linked-dir").symlink_to(base / "docs")
        (base / "linked-outside").symlink_to(base.parent)

        storage = Storage(str(base))
        files = storage.list_files()

        assert "link-in.md" in files
        assert "docs/link-out.md" not in files
        assert "linked-dir/auth.md" not in files
        assert "linked-outside/outside.md" not in files
        assert storage.read_file("link-in.md") == {"text": "# Auth", "source": "link-in.md"}
        with pytest.raises(FileNotFoundError):
            storage.read_file("docs/link-out.md")
        with pytest.raises(FileNotFoundError):
            storage.read_file("linked-outside/outside.md")

    def test_storage_extension_is_compared_exactly(self, base) -> None:
        write(base, "UPPER.MD", "# Upper")

        storage = Storage(str(base))
        assert "UPPER.MD" not in storage.list_files()
        with pytest.raises(FileNotFoundError):
            storage.read_file("UPPER.MD")

    def test_storage_read_file_returns_text_and_source(self, base) -> None:
        assert Storage(str(base)).read_file("docs/sub/deep.md") == {"text": "# Deep", "source": "docs/sub/deep.md"}

    def test_storage_read_bytes_returns_raw_bytes(self, base) -> None:
        content = "Заголовок\n".encode()
        write(base, "russian.md", "Заголовок\n")

        assert Storage(str(base)).read_bytes("russian.md") == content

    def test_storage_read_file_missing_file(self, base) -> None:
        with pytest.raises(FileNotFoundError, match=r"^File not found: missing.md$"):
            Storage(str(base)).read_file("missing.md")

    def test_storage_read_file_rejects_other_extension(self, base) -> None:
        with pytest.raises(FileNotFoundError, match=r"^File not found: script.py$"):
            Storage(str(base)).read_file("script.py")

    def test_storage_read_file_rejects_path_outside_root(self, base) -> None:
        (base.parent / "outside.md").write_text("# Outside", encoding="utf-8")

        with pytest.raises(FileNotFoundError, match=r"^File not found: ../outside.md$"):
            Storage(str(base)).read_file("../outside.md")

    def test_storage_read_file_rejects_excluded_directory(self, base) -> None:
        storage = Storage(str(base), [".obsidian"])

        with pytest.raises(FileNotFoundError, match=r"^File not found: notes/.obsidian/workspace.md$"):
            storage.read_file("notes/.obsidian/workspace.md")
        with pytest.raises(FileNotFoundError):
            storage.read_bytes("notes/.obsidian/workspace.md")

    def test_storage_read_file_permission_denied(self, base) -> None:
        locked = write(base, "locked.md", "# Locked")
        locked.chmod(0o000)
        try:
            with pytest.raises(PermissionError, match=r"^Access denied: locked.md$"):
                Storage(str(base)).read_file("locked.md")
            with pytest.raises(PermissionError, match=r"^Access denied: locked.md$"):
                Storage(str(base)).read_bytes("locked.md")
        finally:
            locked.chmod(0o644)

    def test_storage_read_failure_other_than_permissions_is_not_found(self, base, monkeypatch) -> None:
        def fail(self: Path) -> bytes:
            raise OSError(errno.EIO, "Input/output error")

        monkeypatch.setattr(Path, "read_bytes", fail)
        storage = Storage(str(base))

        with pytest.raises(FileNotFoundError, match=r"^File not found: guide.md$"):
            storage.read_file("guide.md")
        with pytest.raises(FileNotFoundError, match=r"^File not found: guide.md$"):
            storage.read_bytes("guide.md")

    def test_storage_read_file_invalid_utf8(self, base) -> None:
        (base / "broken.md").write_bytes(b"\xff\xfe not text")

        with pytest.raises(UnicodeDecodeError):
            Storage(str(base)).read_file("broken.md")
        assert Storage(str(base)).read_bytes("broken.md") == b"\xff\xfe not text"

    def test_storage_directory_named_like_a_file_is_not_a_file(self, base) -> None:
        (base / "folder.md").mkdir()
        write(base, "folder.md/inner.md", "# Inner")

        storage = Storage(str(base))
        assert "folder.md/inner.md" in storage.list_files()
        with pytest.raises(FileNotFoundError, match=r"^File not found: folder.md$"):
            storage.read_file("folder.md")

from __future__ import annotations

import os
from pathlib import Path


class Storage:
    """Access to the Markdown files of one directory.

    This cell is the boundary of the knowledge base: it decides which files belong to the
    base and gives their content to the rest of the service. Every access to a file goes
    through this cell — for indexing and for reading on request of a client.

    A directory at any depth whose name ends with an excluded suffix does not belong to the
    knowledge base, with all of its content; a file is never matched by a suffix. Only files
    with the extension ``.md`` belong to the base. The storage is immutable after its
    creation — safe for every thread.
    """

    def __init__(self, directory_path: str, exclude_dir_suffixes: list[str] | None = None) -> None:
        """Access to the files of one root directory.

        Args:
            directory_path: Path to the root directory of the knowledge base.
            exclude_dir_suffixes: Suffixes of directory names. None — no directory is excluded.
        """
        self._base = Path(directory_path).resolve()
        self._exclude_dir_suffixes = tuple(suffix for suffix in (exclude_dir_suffixes or []) if suffix)

    @property
    def exclude_dir_suffixes(self) -> list[str]:
        """Suffixes of the excluded directory names. It mirrors the constructor parameter."""
        return list(self._exclude_dir_suffixes)

    def _inside(self, candidate: Path) -> Path | None:
        """The rule of membership: the path as reached when the candidate belongs to the base, else None.

        A candidate is inside when its resolved path is under the root and no directory of
        it, except its file name, ends with an excluded suffix.
        """
        try:
            resolved = candidate.resolve()
            resolved.relative_to(self._base)
        except ValueError:
            return None

        for part in resolved.relative_to(self._base).parts[:-1]:
            if part.endswith(self._exclude_dir_suffixes):
                return None

        return candidate.relative_to(self._base)

    def list_files(self) -> list[str]:
        """List the files of the knowledge base.

        Returns:
            Relative paths of every file of the base, outside the excluded directories.
        """
        files: list[str] = []

        for root, directories, names in os.walk(self._base, followlinks=False):
            directories[:] = [name for name in directories if not name.endswith(self._exclude_dir_suffixes)]

            for name in names:
                if not name.endswith(".md"):
                    continue

                relative = self._inside(Path(root) / name)
                if relative is not None:
                    files.append(str(relative))

        return sorted(files)

    def _locate(self, file_path: str) -> Path:
        """Resolve a relative path to a readable file of the knowledge base.

        Args:
            file_path: Relative path to the file.

        Returns:
            The path of the file as reached from the root.

        Raises:
            FileNotFoundError: If the path leaves the root, leads into an excluded directory,
                has another extension or does not name a regular file.
        """
        candidate = Path(os.path.normpath(self._base / file_path))
        relative = self._inside(candidate)

        if relative is None or not candidate.name.endswith(".md") or not candidate.is_file():
            raise FileNotFoundError(f"File not found: {file_path}")

        return candidate

    def read_bytes(self, file_path: str) -> bytes:
        """Read the raw bytes of one file — what identifies its content.

        Args:
            file_path: Relative path to the file.

        Returns:
            The bytes of the file.

        Raises:
            FileNotFoundError: If the file is missing, outside the base, inside an excluded
                directory or has another extension.
            PermissionError: If the file cannot be read.
        """
        target = self._locate(file_path)

        return self._read(target, file_path)

    def read_file(self, file_path: str) -> dict[str, str]:
        """Read one file as text.

        Args:
            file_path: Relative path to the file.

        Returns:
            The keys "text" and "source" — the text of the file and its relative path.

        Raises:
            FileNotFoundError: If the file is missing, outside the base, inside an excluded
                directory or has another extension.
            PermissionError: If the file cannot be read.
            UnicodeDecodeError: If the bytes of the file are not valid UTF-8.
        """
        target = self._locate(file_path)
        data = self._read(target, file_path)

        return {"text": data.decode("utf-8"), "source": str(target.relative_to(self._base))}

    def _read(self, target: Path, file_path: str) -> bytes:
        """Read the bytes of a located file and translate the failures of the read.

        Args:
            target: The path of the file as reached from the root.
            file_path: Relative path to the file — it names the file in the errors.

        Returns:
            The bytes of the file.

        Raises:
            PermissionError: If the file cannot be read for its permissions.
            FileNotFoundError: If the file cannot be read for any other reason.
        """
        try:
            return target.read_bytes()
        except PermissionError as error:
            raise PermissionError(f"Access denied: {file_path}") from error
        except OSError as error:
            raise FileNotFoundError(f"File not found: {file_path}") from error

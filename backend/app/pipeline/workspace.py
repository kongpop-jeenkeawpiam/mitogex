"""Isolated per-project workspace builder and path-traversal guard."""

from __future__ import annotations

import logging
import os
import re
import shutil
from pathlib import Path, PurePosixPath

logger = logging.getLogger(__name__)

_SAFE_PROJECT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_DRIVE_LETTER_RE = re.compile(r"^[A-Za-z]:")


class PathTraversalError(ValueError):
    """Raised when a project ID or result relative path attempts path traversal."""


class WorkspaceManager:
    """Manages isolated per-project directories (`uploads/`, `Results/`, `Logs/`, `Software/file_log/`)."""

    def __init__(self, data_root: Path, mitogex_root: Path) -> None:
        self.data_root = Path(data_root).resolve()
        self.mitogex_root = Path(mitogex_root).resolve()

    @staticmethod
    def _validate_project_id(project_id: str) -> str:
        if not isinstance(project_id, str) or not project_id.strip():
            raise PathTraversalError("Project ID must be a non-empty string.")
        cleaned = project_id.strip()
        if (
            "\x00" in cleaned
            or "/" in cleaned
            or "\\" in cleaned
            or ".." in cleaned
            or not _SAFE_PROJECT_ID_RE.fullmatch(cleaned)
        ):
            raise PathTraversalError(f"Invalid project ID: {project_id!r}")
        return cleaned

    def get_project_dir(self, project_id: str) -> Path:
        safe_id = self._validate_project_id(project_id)
        projects_root = (self.data_root / "projects").resolve()
        project_dir = (projects_root / safe_id).resolve()
        if not project_dir.is_relative_to(projects_root) or project_dir == projects_root:
            raise PathTraversalError(f"Project path escapes data root: {project_id!r}")
        return project_dir

    def get_uploads_dir(self, project_id: str) -> Path:
        return self.get_project_dir(project_id) / "uploads"

    def get_results_dir(self, project_id: str) -> Path:
        return self.get_project_dir(project_id) / "Results"

    def get_logs_dir(self, project_id: str) -> Path:
        return self.get_project_dir(project_id) / "Logs"

    def prepare_job_workspace(self, project_id: str) -> Path:
        """Create an isolated per-project workspace and symlink shared read-only Software & scripts."""
        project_dir = self.get_project_dir(project_id)
        uploads_dir = self.get_uploads_dir(project_id)
        results_dir = self.get_results_dir(project_id)
        logs_dir = self.get_logs_dir(project_id)
        software_dir = project_dir / "Software"
        file_log_dir = software_dir / "file_log"
        json_log_dir = file_log_dir / "json"

        for directory in (
            project_dir,
            uploads_dir,
            results_dir,
            logs_dir,
            software_dir,
            file_log_dir,
            json_log_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)

        # Link shared scripts directory into Software/scripts
        shared_scripts = self.mitogex_root / "scripts"
        if shared_scripts.is_dir():
            self._ensure_symlink(software_dir / "scripts", shared_scripts)

        # Link shared read-only Software entries (excluding mutable file_log & scripts)
        shared_software = self.mitogex_root / "Software"
        if shared_software.is_dir():
            for child in sorted(shared_software.iterdir()):
                if child.name in {"file_log", "scripts"}:
                    continue
                self._ensure_symlink(software_dir / child.name, child)

        return project_dir

    @staticmethod
    def _ensure_symlink(link_path: Path, target: Path) -> None:
        """Create a symlink if missing; silently skip on platforms lacking symlink privileges."""
        if link_path.exists() or link_path.is_symlink():
            return
        try:
            os.symlink(target, link_path, target_is_directory=target.is_dir())
        except OSError as exc:
            logger.debug(
                "Unable to create symlink %s -> %s (falling back without symlink): %s",
                link_path,
                target,
                exc,
            )

    def safe_resolve_result_file(self, project_id: str, relative_path: str) -> Path:
        """Resolve a file inside `<project_dir>/Results` while blocking any path traversal."""
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise PathTraversalError("Relative path must be a non-empty string.")
        if "\x00" in relative_path:
            raise PathTraversalError("Null byte not allowed in path.")
        if "\\" in relative_path:
            raise PathTraversalError("Backslashes are not allowed in result paths.")
        if relative_path.startswith("/") or _DRIVE_LETTER_RE.match(relative_path):
            raise PathTraversalError("Absolute paths are not allowed.")

        posix = PurePosixPath(relative_path)
        if posix.is_absolute() or any(part in ("..", "") for part in posix.parts):
            raise PathTraversalError(f"Path traversal detected: {relative_path!r}")

        results_root = self.get_results_dir(project_id).resolve()
        candidate_raw = results_root.joinpath(*posix.parts)
        candidate = candidate_raw.resolve()

        if candidate == results_root or not candidate.is_relative_to(results_root):
            raise PathTraversalError(
                f"Resolved path escapes project Results directory: {relative_path!r}"
            )
        return candidate

    def get_workspace_size(self, project_id: str) -> int:
        """Return total size in bytes of files inside the project directory (excluding symlinks)."""
        project_dir = self.get_project_dir(project_id)
        if not project_dir.exists():
            return 0
        total = 0
        for root, dirs, files in os.walk(project_dir, followlinks=False):
            # Do not descend into symlinked directories (e.g. shared Software/)
            dirs[:] = [d for d in dirs if not (Path(root) / d).is_symlink()]
            for filename in files:
                file_path = Path(root) / filename
                if file_path.is_symlink():
                    continue
                try:
                    total += file_path.stat().st_size
                except OSError:
                    continue
        return total

    def cleanup_project_workspace(self, project_id: str) -> int:
        """Remove a project's isolated workspace safely and return reclaimed bytes."""
        project_dir = self.get_project_dir(project_id)
        if not project_dir.exists():
            return 0
        reclaimed = self.get_workspace_size(project_id)
        shutil.rmtree(project_dir, ignore_errors=False)
        return reclaimed

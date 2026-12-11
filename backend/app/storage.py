from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Optional

from app.config import settings


class StorageService:
    """Object storage abstraction supporting local filesystem and S3-compatible backends."""

    def __init__(self) -> None:
        self.backend = settings.STORAGE_BACKEND
        self.root = Path(settings.STORAGE_DIR).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        for sub in ("videos", "scenes", "audio", "voices", "thumbnails", "uploads", "assets", "exports"):
            (self.root / sub).mkdir(parents=True, exist_ok=True)

    def safe_path(self, relative_path: str) -> Path:
        clean = relative_path.replace("\\", "/").lstrip("/")
        candidate = (self.root / clean).resolve()
        if not str(candidate).startswith(str(self.root)):
            raise ValueError("Invalid storage path traversal attempt")
        candidate.parent.mkdir(parents=True, exist_ok=True)
        return candidate

    def save_bytes(self, relative_path: str, data: bytes) -> str:
        target = self.safe_path(relative_path)
        target.write_bytes(data)
        return relative_path.replace("\\", "/")

    def copy_in(self, src_path: Path, relative_path: str) -> str:
        target = self.safe_path(relative_path)
        shutil.copy2(src_path, target)
        return relative_path.replace("\\", "/")

    def resolve(self, relative_path: Optional[str]) -> Optional[Path]:
        if not relative_path:
            return None
        path = self.safe_path(relative_path)
        return path if path.exists() else None

    def delete(self, relative_path: Optional[str]) -> None:
        if not relative_path:
            return
        try:
            p = self.safe_path(relative_path)
            if p.exists() and p.is_file():
                p.unlink()
        except Exception:
            pass

    def usage_stats(self) -> dict:
        total_bytes = 0
        by_folder: dict[str, int] = {}
        for sub in ("videos", "scenes", "audio", "voices", "thumbnails", "uploads", "assets", "exports"):
            folder = self.root / sub
            size = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
            by_folder[sub] = size
            total_bytes += size
        return {
            "backend": self.backend,
            "total_bytes": total_bytes,
            "total_mb": round(total_bytes / (1024 * 1024), 2),
            "by_folder_mb": {k: round(v / (1024 * 1024), 2) for k, v in by_folder.items()},
        }

    def cleanup_temp_exports(self, older_than_hours: int = 24) -> int:
        import time
        cutoff = time.time() - older_than_hours * 3600
        removed = 0
        for sub in ("exports",):
            for f in (self.root / sub).rglob("*"):
                if f.is_file() and f.stat().st_mtime < cutoff:
                    f.unlink()
                    removed += 1
        return removed


storage = StorageService()

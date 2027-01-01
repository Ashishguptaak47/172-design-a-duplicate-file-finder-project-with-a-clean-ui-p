import os
import hashlib
import json
from pathlib import Path
from typing import List, Dict, Callable, Optional
from dataclasses import dataclass, asdict

CHUNK_SIZE = 8192  # 8 KB

def format_bytes(size: int) -> str:
    """Format byte count into human readable format."""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if abs(size) < 1024.0:
            return f"{size:3.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} PB"

@dataclass
class DuplicateReport:
    total_files_scanned: int
    total_size_scanned: int
    wasted_bytes: int
    duplicates: Dict[str, List[str]]

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(asdict(self), indent=indent)

class DuplicateFinder:
    def __init__(self, hash_algorithm: str = "sha256"):
        self.hash_algorithm = hash_algorithm

    def _get_hasher(self):
        return getattr(hashlib, self.hash_algorithm)()

    def compute_partial_hash(self, filepath: Path) -> str:
        """Hash only the first CHUNK_SIZE bytes of the file."""
        hasher = self._get_hasher()
        try:
            with open(filepath, "rb") as f:
                chunk = f.read(CHUNK_SIZE)
                hasher.update(chunk)
            return hasher.hexdigest()
        except (PermissionError, OSError):
            return ""

    def compute_full_hash(self, filepath: Path, cancel_check: Optional[Callable[[], bool]] = None) -> str:
        """Hash the complete file."""
        hasher = self._get_hasher()
        try:
            with open(filepath, "rb") as f:
                while chunk := f.read(CHUNK_SIZE):
                    if cancel_check and cancel_check():
                        return ""
                    hasher.update(chunk)
            return hasher.hexdigest()
        except (PermissionError, OSError):
            return ""

    def scan(
        self, 
        target_dir: str | Path, 
        progress_callback: Optional[Callable[[str, int, int], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None
    ) -> DuplicateReport:
        target_path = Path(target_dir).resolve()
        if not target_path.exists() or not target_path.is_dir():
            raise ValueError(f"Invalid target directory: {target_dir}")

        # Stage 1: Fast scan & group files by size
        files_by_size: Dict[int, List[Path]] = {}
        total_files = 0
        total_size = 0

        for root, _, files in os.walk(target_path):
            if cancel_check and cancel_check():
                break
            for file_name in files:
                file_path = Path(root) / file_name
                try:
                    if file_path.is_file() and not file_path.is_symlink():
                        st_size = file_path.stat().st_size
                        if st_size > 0:
                            files_by_size.setdefault(st_size, []).append(file_path)
                            total_files += 1
                            total_size += st_size
                except (PermissionError, OSError):
                    continue

        # Filter size candidates (must have > 1 file)
        size_candidates = {sz: paths for sz, paths in files_by_size.items() if len(paths) > 1}

        # Stage 2: Partial Hashing
        partial_hash_groups: Dict[tuple, List[Path]] = {}
        total_partial_candidates = sum(len(p) for p in size_candidates.values())
        scanned_partial = 0

        for sz, paths in size_candidates.items():
            for p in paths:
                if cancel_check and cancel_check():
                    break
                scanned_partial += 1
                if progress_callback:
                    progress_callback(f"Partial Hashing: {p.name}", scanned_partial, total_partial_candidates)
                phash = self.compute_partial_hash(p)
                if phash:
                    partial_hash_groups.setdefault((sz, phash), []).append(p)

        partial_candidates = {
            k: paths for k, paths in partial_hash_groups.items() if len(paths) > 1
        }

        # Stage 3: Full Hashing
        full_hash_groups: Dict[str, List[Path]] = {}
        total_full_candidates = sum(len(p) for p in partial_candidates.values())
        scanned_full = 0

        for (sz, phash), paths in partial_candidates.items():
            for p in paths:
                if cancel_check and cancel_check():
                    break
                scanned_full += 1
                if progress_callback:
                    progress_callback(f"Full Hashing: {p.name}", scanned_full, total_full_candidates)
                fhash = self.compute_full_hash(p, cancel_check)
                if fhash:
                    full_hash_groups.setdefault(fhash, []).append(p)

        # Final compilation
        duplicates: Dict[str, List[str]] = {}
        wasted_bytes = 0

        for fhash, paths in full_hash_groups.items():
            if len(paths) > 1:
                duplicates[fhash] = [str(p) for p in paths]
                try:
                    file_sz = paths[0].stat().st_size
                    wasted_bytes += file_sz * (len(paths) - 1)
                except (PermissionError, OSError):
                    pass

        return DuplicateReport(
            total_files_scanned=total_files,
            total_size_scanned=total_size,
            wasted_bytes=wasted_bytes,
            duplicates=duplicates
        )

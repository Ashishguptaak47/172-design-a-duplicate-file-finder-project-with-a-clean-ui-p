import os
from pathlib import Path
import pytest
from duplicate_finder.core import DuplicateFinder, format_bytes

@pytest.fixture
def temp_workspace(tmp_path):
    """Creates a temporary directory structure with duplicate and unique files."""
    dir_a = tmp_path / "folder_a"
    dir_b = tmp_path / "folder_b"
    dir_a.mkdir()
    dir_b.mkdir()

    # Content blocks
    content1 = b"Hello World! Duplicate Content 1" * 100
    content2 = b"Hello World! Duplicate Content 2" * 100
    unique_content = b"Unique Content Standard File"

    # Files in folder_a
    file1 = dir_a / "file1.txt"
    file2 = dir_a / "file2.txt"
    unique1 = dir_a / "unique1.txt"

    # Files in folder_b
    file1_copy = dir_b / "file1_copy.txt"
    file2_copy = dir_b / "file2_copy.txt"

    file1.write_bytes(content1)
    file1_copy.write_bytes(content1)

    file2.write_bytes(content2)
    file2_copy.write_bytes(content2)

    unique1.write_bytes(unique_content)

    return tmp_path

def test_format_bytes():
    assert format_bytes(500) == "500.0 B"
    assert format_bytes(1024) == "1.0 KB"
    assert format_bytes(1048576) == "1.0 MB"

def test_duplicate_finder_scan(temp_workspace):
    finder = DuplicateFinder()
    report = finder.scan(temp_workspace)

    assert report.total_files_scanned == 5
    assert len(report.duplicates) == 2
    assert report.wasted_bytes > 0

    # Verify each duplicate group has 2 paths
    for fhash, paths in report.duplicates.items():
        assert len(paths) == 2

def test_nonexistent_directory():
    finder = DuplicateFinder()
    with pytest.raises(ValueError):
        finder.scan("/path/that/does/not/exist/ever")

def test_same_size_different_content(tmp_path):
    # Create two files with exact same size but different content
    file_a = tmp_path / "a.bin"
    file_b = tmp_path / "b.bin"

    file_a.write_bytes(b"A" * 1024)
    file_b.write_bytes(b"B" * 1024)

    finder = DuplicateFinder()
    report = finder.scan(tmp_path)

    assert report.total_files_scanned == 2
    assert len(report.duplicates) == 0
    assert report.wasted_bytes == 0

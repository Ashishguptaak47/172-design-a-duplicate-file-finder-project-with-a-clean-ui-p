# Fast Duplicate File Finder

A high-performance, cross-platform duplicate file finder built in Python. Features a modern Tkinter GUI and a fast multi-stage hashing engine that minimizes disk I/O.

## Features
- **Fast 3-Stage Scanning Engine**:
  1. Group by file size
  2. Compare partial hashes (first 8 KB)
  3. Compare full SHA-256 hashes only when necessary
- **Clean Graphical Interface (GUI)**:
  - Responsive threaded architecture (no UI freezing)
  - Tree view displaying duplicate groups with size breakdown
  - Automated auto-selection rules (e.g. keep newest, keep oldest, select all duplicates except first)
  - Permanent file deletion with safety confirmation
- **Command Line Interface (CLI)**:
  - Full headless scan mode with JSON / text output support
- **Unit Tests**:
  - Complete test suite using `pytest` and temporary directory fixtures

## Quick Start

### Requirements
- Python 3.8+
- Standard library (`tkinter` is included with standard Python installations)

### Running the Application

Launch GUI mode:
```bash
python main.py
```

Launch CLI mode:
```bash
python main.py --cli /path/to/directory --export report.json
```

### Running Tests
```bash
pip install -r requirements.txt
pytest
```

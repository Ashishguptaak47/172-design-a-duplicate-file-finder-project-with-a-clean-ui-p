import sys
import argparse
from pathlib import Path
from duplicate_finder.core import DuplicateFinder, format_bytes

def run_cli(args):
    print(f"Scanning directory: {args.directory}")
    finder = DuplicateFinder()

    def progress(msg, current, total):
        percent = (current / total * 100) if total > 0 else 0
        print(f"\r[{percent:5.1f}%] {msg:<60}", end="", flush=True)

    try:
        report = finder.scan(args.directory, progress_callback=progress)
        print("\n\n=== Duplicate Scan Report ===")
        print(f"Total Files Scanned: {report.total_files_scanned}")
        print(f"Total Data Scanned:  {format_bytes(report.total_size_scanned)}")
        print(f"Wasted Storage Space:{format_bytes(report.wasted_bytes)}")
        print(f"Duplicate Groups:    {len(report.duplicates)}\n")

        for idx, (fhash, paths) in enumerate(report.duplicates.items(), start=1):
            print(f"Group #{idx} (Hash: {fhash[:8]}...):")
            for p in paths:
                print(f"  - {p}")

        if args.export:
            with open(args.export, "w", encoding="utf-8") as f:
                f.write(report.to_json())
            print(f"\nReport exported to {args.export}")
    except Exception as e:
        print(f"\nError during scan: {e}", file=sys.stderr)
        sys.exit(1)

def main():
    parser = argparse.ArgumentParser(description="Fast Duplicate File Finder")
    parser.add_argument("directory", nargs="?", help="Directory to scan for duplicate files")
    parser.add_argument("--cli", action="store_true", help="Run in CLI mode without GUI")
    parser.add_argument("--export", type=str, help="Path to export scan report as JSON")
    args = parser.parse_args()

    if args.cli or args.directory:
        if not args.directory:
            parser.error("Directory argument is required when using --cli mode.")
        run_cli(args)
    else:
        try:
            from duplicate_finder.gui import DuplicateFinderGUI
            app = DuplicateFinderGUI()
            app.mainloop()
        except ImportError as e:
            print(f"GUI unavailable ({e}). Falling back to CLI argument parser.")
            parser.print_help()

if __name__ == "__main__":
    main()

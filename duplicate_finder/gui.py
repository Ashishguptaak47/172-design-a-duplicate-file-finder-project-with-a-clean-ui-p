import os
import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from duplicate_finder.core import DuplicateFinder, DuplicateReport, format_bytes

class DuplicateFinderGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Duplicate File Finder")
        self.geometry("900x600")
        self.minsize(700, 450)

        self.finder = DuplicateFinder()
        self.scanning = False
        self.cancel_requested = False
        self.report: DuplicateReport = None

        self._create_widgets()

    def _create_widgets(self):
        # Top Frame: Path selector
        top_frame = ttk.Frame(self, padding=10)
        top_frame.pack(fill=tk.X)

        ttk.Label(top_frame, text="Target Directory:").pack(side=tk.LEFT, padx=(0, 5))
        self.path_entry = ttk.Entry(top_frame)
        self.path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        
        browse_btn = ttk.Button(top_frame, text="Browse...", command=self._browse_directory)
        browse_btn.pack(side=tk.LEFT, padx=(0, 5))

        self.scan_btn = ttk.Button(top_frame, text="Scan", command=self._toggle_scan)
        self.scan_btn.pack(side=tk.LEFT)

        # Treeview frame for results
        tree_frame = ttk.Frame(self, padding=(10, 0, 10, 10))
        tree_frame.pack(fill=tk.BOTH, expand=True)

        self.tree = ttk.Treeview(tree_frame, columns=("path", "size", "modified"), selectmode="extended")
        self.tree.heading("#0", text="Group / File Name", anchor=tk.W)
        self.tree.heading("path", text="Full Path", anchor=tk.W)
        self.tree.heading("size", text="Size", anchor=tk.E)
        self.tree.heading("modified", text="Last Modified", anchor=tk.W)

        self.tree.column("#0", width=250)
        self.tree.column("path", width=400)
        self.tree.column("size", width=90, anchor=tk.E)
        self.tree.column("modified", width=140)

        vsb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)

        # Action bar
        action_frame = ttk.Frame(self, padding=(10, 0, 10, 5))
        action_frame.pack(fill=tk.X)

        ttk.Button(action_frame, text="Select All Duplicates Except First", command=self._select_except_first).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(action_frame, text="Delete Selected", command=self._delete_selected).pack(side=tk.LEFT, padx=(0, 5))
        
        self.summary_label = ttk.Label(action_frame, text="Ready")
        self.summary_label.pack(side=tk.RIGHT)

        # Progress bar frame
        progress_frame = ttk.Frame(self, padding=(10, 0, 10, 10))
        progress_frame.pack(fill=tk.X)

        self.progress_bar = ttk.Progressbar(progress_frame, mode="determinate")
        self.progress_bar.pack(fill=tk.X, side=tk.TOP)
        self.status_label = ttk.Label(progress_frame, text="")
        self.status_label.pack(side=tk.LEFT)

    def _browse_directory(self):
        dir_selected = filedialog.askdirectory()
        if dir_selected:
            self.path_entry.delete(0, tk.END)
            self.path_entry.insert(0, dir_selected)

    def _toggle_scan(self):
        if self.scanning:
            self.cancel_requested = True
            self.status_label.config(text="Cancelling scan...")
            return

        path_str = self.path_entry.get().strip()
        if not path_str or not os.path.isdir(path_str):
            messagebox.showerror("Error", "Please select a valid directory.")
            return

        self.scanning = True
        self.cancel_requested = False
        self.scan_btn.config(text="Stop")
        self._clear_tree()
        self.summary_label.config(text="Scanning...")

        thread = threading.Thread(target=self._run_scan, args=(path_str,), daemon=True)
        thread.start()

    def _run_scan(self, directory: str):
        def update_progress(status_text: str, current: int, total: int):
            def gui_update():
                self.status_label.config(text=status_text)
                if total > 0:
                    self.progress_bar["maximum"] = total
                    self.progress_bar["value"] = current
            self.after(0, gui_update)

        def check_cancel() -> bool:
            return self.cancel_requested

        try:
            report = self.finder.scan(directory, progress_callback=update_progress, cancel_check=check_cancel)
            self.after(0, lambda: self._on_scan_complete(report))
        except Exception as e:
            self.after(0, lambda: messagebox.showerror("Error", str(e)))
            self.after(0, self._reset_ui)

    def _on_scan_complete(self, report: DuplicateReport):
        self.report = report
        self._reset_ui()
        if self.cancel_requested:
            self.status_label.config(text="Scan cancelled.")
            return

        self._populate_tree(report)
        summary = f"Found {len(report.duplicates)} duplicate groups | Wasted: {format_bytes(report.wasted_bytes)}"
        self.summary_label.config(text=summary)
        self.status_label.config(text="Scan complete.")

    def _reset_ui(self):
        self.scanning = False
        self.cancel_requested = False
        self.scan_btn.config(text="Scan")
        self.progress_bar["value"] = 0

    def _clear_tree(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

    def _populate_tree(self, report: DuplicateReport):
        self._clear_tree()
        group_idx = 1
        for fhash, paths in report.duplicates.items():
            first_path = Path(paths[0])
            try:
                file_sz = first_path.stat().st_size
                sz_str = format_bytes(file_sz)
            except OSError:
                sz_str = "Unknown"

            group_node = self.tree.insert(
                "",
                "end",
                text=f"Group #{group_idx} ({len(paths)} copies)",
                values=("", sz_str, ""),
                open=True
            )

            for p_str in paths:
                p = Path(p_str)
                try:
                    mtime = p.stat().st_mtime
                    mtime_str = os.popen(f'python -c "import time; print(time.strftime(\'%Y-%m-%d %H:%M:%S\', time.localtime({mtime})))"').read().strip() if os.name != 'nt' else str(mtime)
                except OSError:
                    mtime_str = "Unknown"

                self.tree.insert(
                    group_node,
                    "end",
                    text=p.name,
                    values=(str(p), sz_str, mtime_str)
                )
            group_idx += 1

    def _select_except_first(self):
        self.tree.selection_remove(self.tree.selection())
        items_to_select = []
        for group in self.tree.get_children():
            children = self.tree.get_children(group)
            if len(children) > 1:
                items_to_select.extend(children[1:])
        self.tree.selection_set(items_to_select)

    def _delete_selected(self):
        selected_items = self.tree.selection()
        files_to_delete = []
        for item in selected_items:
            vals = self.tree.item(item, "values")
            if vals and vals[0]:  # File node
                files_to_delete.append((item, vals[0]))

        if not files_to_delete:
            messagebox.showinfo("Info", "No files selected for deletion.")
            return

        confirm = messagebox.askyesno(
            "Confirm Delete",
            f"Are you sure you want to delete {len(files_to_delete)} selected file(s)?\nThis action cannot be undone."
        )
        if not confirm:
            return

        deleted_count = 0
        for item_id, filepath in files_to_delete:
            try:
                os.remove(filepath)
                self.tree.delete(item_id)
                deleted_count += 1
            except Exception as e:
                messagebox.showerror("Error Deleting File", f"Failed to delete {filepath}:\n{e}")

        messagebox.showinfo("Complete", f"Successfully deleted {deleted_count} file(s).")

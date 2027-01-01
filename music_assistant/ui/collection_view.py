"""Reusable collection table and editor."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from music_assistant.i18n import t


class CollectionView(ttk.Frame):
    def __init__(
        self,
        parent: tk.Misc,
        app,
        title: str,
        collection: str,
        columns: tuple[tuple[str, str], ...],
        fields: tuple[tuple[str, str, object], ...],
    ) -> None:
        super().__init__(parent, padding=24)
        self.app = app
        self.collection = collection
        self.columns = columns
        self.fields = fields
        header = ttk.Frame(self)
        header.pack(fill="x")
        ttk.Label(header, text=title, style="Title.TLabel").pack(side="left")
        ttk.Button(header, text=t("refresh"), command=self.refresh).pack(side="right")
        controls = ttk.Frame(self)
        controls.pack(fill="x", pady=(18, 10))
        self.search = ttk.Entry(controls)
        self.search.pack(side="left", fill="x", expand=True)
        self.search.bind("<KeyRelease>", lambda _e: self.refresh())
        ttk.Button(controls, text=t("add"), command=self.add).pack(side="right", padx=(8, 0))
        ttk.Button(controls, text=t("edit"), command=self.edit).pack(side="right", padx=(8, 0))
        ttk.Button(controls, text=t("delete"), command=self.delete).pack(side="right")

        self.tree = ttk.Treeview(
            self,
            columns=[key for key, _ in columns],
            show="headings",
            selectmode="browse",
        )
        for key, heading in columns:
            self.tree.heading(key, text=heading)
            self.tree.column(key, width=180, stretch=True)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<Double-1>", lambda _e: self.edit())

    def rows(self) -> list[dict]:
        return self.app.manager.data.get(self.collection, [])

    def row_key(self, row: dict) -> str:
        if row.get("id"):
            return str(row["id"])
        return "|".join(str(row.get(key, "")) for key in ("trackId", "sourceId", "referenceUrl"))

    def refresh(self) -> None:
        needle = self.search.get().casefold()
        for item in self.tree.get_children():
            self.tree.delete(item)
        for row in self.rows():
            display = []
            for key, _ in self.columns:
                value = row.get(key)
                if isinstance(value, list):
                    value = ", ".join(str(x) for x in value)
                display.append("" if value is None else str(value))
            if needle and needle not in " ".join(display).casefold():
                continue
            self.tree.insert("", "end", iid=self.row_key(row), values=display)

    def selected(self) -> dict | None:
        selected = self.tree.selection()
        if not selected:
            return None
        record_id = selected[0]
        return next((row for row in self.rows() if self.row_key(row) == record_id), None)

    def add(self) -> None:
        from music_assistant.ui.dialogs import RecordDialog

        dialog = RecordDialog(self, f"Add {self.collection}", list(self.fields))
        values = dialog.show()
        if values is None:
            return
        from music_assistant.core.content_service import next_id

        record = dict(values)
        if self.collection != "trackSources":
            record = {"id": next_id(self.collection[:-1].lower(), self.rows()), **record}
        record = self.app.normalize_record(record)
        self.rows().append(record)
        self.app.changed()
        self.refresh()

    def edit(self) -> None:
        from music_assistant.ui.dialogs import RecordDialog

        record = self.selected()
        if not record:
            messagebox.showinfo("Music Assistant", "Select a record first.")
            return
        dialog = RecordDialog(self, f"Edit {self.collection}", list(self.fields), record)
        values = dialog.show()
        if values is None:
            return
        record.update(self.app.normalize_record(values))
        self.app.changed()
        self.refresh()

    def delete(self) -> None:
        record = self.selected()
        if not record:
            messagebox.showinfo("Music Assistant", "Select a record first.")
            return
        if not messagebox.askyesno(
            "Confirm deletion",
            f"Delete {record.get('id')}?\nRelated references may be affected.",
            icon="warning",
        ):
            return
        affected = self.app.cleanup_relationships(self.collection, record)
        if affected:
            messagebox.showinfo(
                "Relationships updated",
                f"Removed {len(affected)} related reference(s): {', '.join(affected)}",
            )
        self.rows().remove(record)
        self.app.changed()
        self.refresh()

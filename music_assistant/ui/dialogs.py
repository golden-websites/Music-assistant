"""Reusable Tkinter dialogs."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk


class RecordDialog(tk.Toplevel):
    """Small form dialog that builds values from a declarative field list."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        fields: list[tuple[str, str, object]],
        value: dict | None = None,
    ) -> None:
        super().__init__(parent)
        self.title(title)
        self.transient(parent)
        self.grab_set()
        self.result: dict | None = None
        self._widgets: dict[str, tk.Widget] = {}
        value = value or {}
        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        for row, (name, label, kind) in enumerate(fields):
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", pady=4)
            initial = value.get(name, "")
            if kind == "multi":
                widget = tk.Text(body, width=44, height=3, wrap="word")
                widget.insert("1.0", "\n".join(str(x) for x in initial or []))
            elif kind == "long":
                widget = tk.Text(body, width=44, height=5, wrap="word")
                widget.insert("1.0", str(initial or ""))
            elif kind == "options":
                widget = ttk.Combobox(body, width=41, values=initial[1], state="readonly")
                widget.set(initial[0] or "")
            else:
                widget = ttk.Entry(body, width=44)
                widget.insert(0, "" if initial is None else str(initial))
            widget.grid(row=row, column=1, sticky="ew", pady=4)
            self._widgets[name] = widget
        buttons = ttk.Frame(body)
        buttons.grid(row=len(fields), column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(buttons, text="OK", command=self._accept).pack(side="right")
        body.columnconfigure(1, weight=1)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def _accept(self) -> None:
        result = {}
        for name, widget in self._widgets.items():
            if isinstance(widget, tk.Text):
                text = widget.get("1.0", "end").strip()
                result[name] = text
            else:
                result[name] = widget.get()
        self.result = result
        self.destroy()

    def show(self) -> dict | None:
        self.wait_window()
        return self.result

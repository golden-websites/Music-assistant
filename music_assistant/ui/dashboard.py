"""Dashboard overview."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from music_assistant.i18n import t


class Dashboard(ttk.Frame):
    def __init__(self, parent: tk.Misc, app) -> None:
        super().__init__(parent, padding=24)
        self.app = app
        ttk.Label(self, text=t("dashboard"), style="Title.TLabel").pack(anchor="w")
        self.grid_frame = ttk.Frame(self)
        self.grid_frame.pack(fill="both", expand=True, pady=(24, 0))
        self.grid_frame.columnconfigure((0, 1), weight=1)
        self.cards: dict[str, ttk.Label] = {}
        self.refresh()

    def refresh(self) -> None:
        data = self.app.manager.data
        source_counts = {}
        for row in data.get("trackSources", []):
            source_counts[row.get("trackId")] = source_counts.get(row.get("trackId"), 0) + 1
        tracks = data.get("tracks", [])
        metrics = [
            ("Total tracks", len(tracks)),
            ("Total artists", len(data.get("artists", []))),
            ("Total playlists", len(data.get("playlists", []))),
            ("Total genres", len(data.get("genres", []))),
            ("Total languages", len(data.get("languages", []))),
            ("Missing Spotify", sum(not x.get("spotifyUrl") for x in tracks)),
            ("Missing sources", sum(not source_counts.get(x.get("id")) for x in tracks)),
            ("Incomplete metadata", sum(
                not (x.get("artistIds") and x.get("genreIds") and x.get("moodIds"))
                for x in tracks
            )),
        ]
        for widget in self.grid_frame.winfo_children():
            widget.destroy()
        for index, (label, value) in enumerate(metrics):
            card = ttk.Frame(self.grid_frame, style="Card.TFrame", padding=18)
            card.grid(row=index // 2, column=index % 2, sticky="nsew", padx=8, pady=8)
            ttk.Label(card, text=str(value), style="Metric.TLabel").pack(anchor="w")
            ttk.Label(card, text=label).pack(anchor="w", pady=(6, 0))
        for row in range((len(metrics) + 1) // 2):
            self.grid_frame.rowconfigure(row, weight=1)

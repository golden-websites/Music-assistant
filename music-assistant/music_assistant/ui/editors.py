"""Human-readable editors for records with relationships."""

from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox, ttk

from music_assistant.core.spotify_service import SpotifyArtworkError, fetch_spotify_artwork
from music_assistant.ui.dialogs import MultiSelectDialog


class TrackEditor(tk.Toplevel):
    def __init__(self, parent: tk.Misc, app, record: dict | None = None) -> None:
        super().__init__(parent)
        self.app = app
        self.record = record or {}
        self.result: dict | None = None
        self.title("Edit Track" if record else "Add Track")
        self.transient(parent)
        self.grab_set()
        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        self.title_var = tk.StringVar(value=self.record.get("title", ""))
        self.spotify_var = tk.StringVar(value=self.record.get("spotifyUrl") or "")
        self.cover_var = tk.StringVar(value=self.record.get("cover") or "")
        self.artist_ids = list(self.record.get("artistIds", []))
        self.language_ids = list(self.record.get("languageIds", []))
        self.genre_ids = list(self.record.get("genreIds", []))
        self.mood_ids = list(self.record.get("moodIds", []))
        ttk.Label(body, text="Track title").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(body, textvariable=self.title_var, width=48).grid(row=0, column=1, sticky="ew", pady=4)
        self._relationship_row(body, 1, "Artists", "artists", "artist_ids")
        self._relationship_row(body, 2, "Languages", "languages", "language_ids")
        self._relationship_row(body, 3, "Genres", "genres", "genre_ids")
        self._relationship_row(body, 4, "Moods", "moods", "mood_ids")
        ttk.Label(body, text="Spotify URL").grid(row=5, column=0, sticky="w", pady=4)
        ttk.Entry(body, textvariable=self.spotify_var, width=48).grid(row=5, column=1, sticky="ew", pady=4)
        ttk.Label(body, text="Cover artwork").grid(row=6, column=0, sticky="w", pady=4)
        cover = ttk.Entry(body, textvariable=self.cover_var, width=48)
        cover.grid(row=6, column=1, sticky="ew", pady=4)
        ttk.Button(body, text="Fetch Artwork", command=self._fetch_artwork).grid(row=7, column=1, sticky="w")
        buttons = ttk.Frame(body)
        buttons.grid(row=8, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(buttons, text="Save", command=self._accept).pack(side="right", padx=(0, 8))
        body.columnconfigure(1, weight=1)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def _relationship_row(self, parent: ttk.Frame, row: int, label: str, collection: str, attr: str) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=4)
        value = tk.StringVar()
        setattr(self, f"{attr}_label", value)
        entry = ttk.Entry(parent, textvariable=value, width=48, state="readonly")
        entry.grid(row=row, column=1, sticky="ew", pady=4)
        ttk.Button(parent, text="Choose...", command=lambda: self._choose(collection, attr)).grid(row=row, column=2, padx=(8, 0))
        self._update_label(attr)

    def _choose(self, collection: str, attr: str) -> None:
        options = [(str(row["id"]), str(row.get("name") or row.get("title") or row["id"]))
                   for row in self.app.manager.data.get(collection, [])]
        selected = getattr(self, attr)
        dialog = MultiSelectDialog(self, f"Choose {collection}", options, selected)
        result = dialog.show()
        if result is not None:
            setattr(self, attr, result)
            self._update_label(attr)

    def _update_label(self, attr: str) -> None:
        collection = {"artist_ids": "artists", "language_ids": "languages",
                      "genre_ids": "genres", "mood_ids": "moods"}[attr]
        records = self.app.manager.data.get(collection, [])
        labels = {str(row["id"]): str(row.get("name") or row["id"]) for row in records}
        getattr(self, f"{attr}_label").set(", ".join(labels.get(x, x) for x in getattr(self, attr)))

    def _fetch_artwork(self) -> None:
        url = self.spotify_var.get().strip()
        if not url:
            messagebox.showinfo("Spotify artwork", "Enter a Spotify URL first.")
            return

        def worker() -> None:
            try:
                cover = fetch_spotify_artwork(url)
                self.after(0, lambda: self.cover_var.set(cover))
            except (SpotifyArtworkError, OSError) as exc:
                self.after(0, lambda: messagebox.showerror("Spotify artwork", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _accept(self) -> None:
        title = self.title_var.get().strip()
        if not title:
            messagebox.showerror("Track", "Track title is required.")
            return
        self.result = {
            "title": title,
            "artistIds": list(self.artist_ids),
            "languageIds": list(self.language_ids),
            "genreIds": list(self.genre_ids),
            "moodIds": list(self.mood_ids),
            "spotifyUrl": self.spotify_var.get().strip() or None,
            "cover": self.cover_var.get().strip() or None,
        }
        self.destroy()

    def show(self) -> dict | None:
        self.wait_window()
        return self.result


class PlaylistEditor(tk.Toplevel):
    def __init__(self, parent: tk.Misc, app, record: dict | None = None) -> None:
        super().__init__(parent)
        self.app = app
        self.record = record or {}
        self.result: dict | None = None
        self.title("Edit Playlist" if record else "Add Playlist")
        self.transient(parent)
        self.grab_set()
        self.name_var = tk.StringVar(value=self.record.get("name", ""))
        self.platform_var = tk.StringVar(value=self.record.get("platform", ""))
        self.owner_var = tk.StringVar(value=self.record.get("owner", ""))
        self.url_var = tk.StringVar(value=self.record.get("url", ""))
        self.selected_ids = list(self.record.get("trackIds", []))
        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        fields = (
            ("Playlist name", self.name_var),
            ("Platform", self.platform_var),
            ("Owner", self.owner_var),
            ("Spotify playlist URL", self.url_var),
        )
        for row, (label, variable) in enumerate(fields):
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", pady=4)
            ttk.Entry(body, textvariable=variable, width=48).grid(row=row, column=1, sticky="ew", pady=4)
        picker = ttk.Frame(body)
        picker.grid(row=4, column=0, columnspan=2, sticky="nsew", pady=(12, 0))
        picker.columnconfigure((0, 2), weight=1)
        picker.rowconfigure(1, weight=1)
        self.search_var = tk.StringVar()
        ttk.Entry(picker, textvariable=self.search_var).grid(row=0, column=0, sticky="ew")
        self.search_var.trace_add("write", lambda *_args: self._refresh())
        ttk.Label(picker, text="Available tracks").grid(row=0, column=0, sticky="sw", pady=(0, 22))
        ttk.Label(picker, text="Selected tracks (ordered)").grid(row=0, column=2, sticky="sw", pady=(0, 22))
        self.available = tk.Listbox(picker, selectmode="extended", height=14)
        self.available.grid(row=1, column=0, sticky="nsew")
        controls = ttk.Frame(picker)
        controls.grid(row=1, column=1, padx=8)
        ttk.Button(controls, text="Add >", command=self._add).pack(pady=3)
        ttk.Button(controls, text="< Remove", command=self._remove).pack(pady=3)
        ttk.Button(controls, text="Move Up", command=lambda: self._move(-1)).pack(pady=3)
        ttk.Button(controls, text="Move Down", command=lambda: self._move(1)).pack(pady=3)
        self.selected = tk.Listbox(picker, selectmode="extended", height=14)
        self.selected.grid(row=1, column=2, sticky="nsew")
        self._refresh()
        buttons = ttk.Frame(body)
        buttons.grid(row=5, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(buttons, text="Save", command=self._accept).pack(side="right", padx=(0, 8))
        body.rowconfigure(4, weight=1)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def _track_label(self, track: dict) -> str:
        artist_map = {str(row["id"]): str(row.get("name") or "") for row in self.app.manager.data.get("artists", [])}
        artists = ", ".join(artist_map.get(str(x), str(x)) for x in track.get("artistIds", []))
        cover = " • artwork" if track.get("cover") else ""
        return f"{track.get('title', '?')} — {artists or 'Unknown artist'}{cover}"

    def _refresh(self) -> None:
        needle = self.search_var.get().casefold()
        self.available.delete(0, "end")
        selected = set(self.selected_ids)
        self._available_rows = []
        for track in self.app.manager.data.get("tracks", []):
            label = self._track_label(track)
            if needle and needle not in label.casefold():
                continue
            if str(track.get("id")) in selected:
                continue
            self._available_rows.append(track)
            self.available.insert("end", label)
        self.selected.delete(0, "end")
        track_map = {str(row["id"]): row for row in self.app.manager.data.get("tracks", [])}
        for track_id in self.selected_ids:
            track = track_map.get(str(track_id))
            self.selected.insert("end", self._track_label(track) if track else str(track_id))

    def _add(self) -> None:
        for index in reversed(self.available.curselection()):
            track_id = str(self._available_rows[index].get("id"))
            if track_id not in self.selected_ids:
                self.selected_ids.append(track_id)
        self._refresh()

    def _remove(self) -> None:
        for index in reversed(self.selected.curselection()):
            del self.selected_ids[index]
        self._refresh()

    def _move(self, offset: int) -> None:
        selected = list(self.selected.curselection())
        if not selected:
            return
        if offset < 0:
            selected.sort()
            for index in selected:
                if index > 0:
                    self.selected_ids[index - 1], self.selected_ids[index] = (
                        self.selected_ids[index], self.selected_ids[index - 1]
                    )
        else:
            selected.sort(reverse=True)
            for index in selected:
                if index < len(self.selected_ids) - 1:
                    self.selected_ids[index], self.selected_ids[index + 1] = (
                        self.selected_ids[index + 1], self.selected_ids[index]
                    )
        self._refresh()
        for index in range(len(self.selected_ids)):
            if index in [max(0, i + offset) for i in selected]:
                self.selected.selection_set(index)

    def _accept(self) -> None:
        name = self.name_var.get().strip()
        if not name:
            messagebox.showerror("Playlist", "Playlist name is required.")
            return
        self.result = {
            "name": name,
            "platform": self.platform_var.get().strip(),
            "owner": self.owner_var.get().strip() or None,
            "url": self.url_var.get().strip() or None,
            "trackIds": list(self.selected_ids),
        }
        self.destroy()

    def show(self) -> dict | None:
        self.wait_window()
        return self.result


class TrackSourceEditor(tk.Toplevel):
    def __init__(self, parent: tk.Misc, app, record: dict | None = None) -> None:
        super().__init__(parent)
        self.app = app
        self.record = record or {}
        self.result: dict | None = None
        self.title("Edit Track Reference" if record else "Add Track Reference")
        self.transient(parent)
        self.grab_set()
        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        self.track_var = tk.StringVar(value=self.record.get("trackId", ""))
        self.source_var = tk.StringVar(value=self.record.get("sourceId", ""))
        self.url_var = tk.StringVar(value=self.record.get("referenceUrl", ""))
        tracks = [(str(row["id"]), str(row.get("title") or row["id"]))
                  for row in app.manager.data.get("tracks", [])]
        sources = [(str(row["id"]), str(row.get("name") or row["id"]))
                   for row in app.manager.data.get("sources", [])]
        self.track_map = dict(tracks)
        self.source_map = dict(sources)
        track_values = [f"{label} [{record_id}]" for record_id, label in tracks]
        source_values = [f"{label} [{record_id}]" for record_id, label in sources]
        initial_track = self.record.get("trackId", tracks[0][0] if tracks else "")
        initial_source = self.record.get("sourceId", sources[0][0] if sources else "")
        self.track_var.set(next((x for x in track_values if x.endswith(f"[{initial_track}]")), initial_track))
        self.source_var.set(next((x for x in source_values if x.endswith(f"[{initial_source}]")), initial_source))
        ttk.Label(body, text="Track").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Combobox(body, textvariable=self.track_var,
                     values=track_values,
                     width=48, state="readonly").grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Label(body, text="Source").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Combobox(body, textvariable=self.source_var,
                     values=source_values,
                     width=48, state="readonly").grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Label(body, text="Exact reference URL").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Entry(body, textvariable=self.url_var, width=48).grid(row=2, column=1, sticky="ew", pady=4)
        buttons = ttk.Frame(body)
        buttons.grid(row=3, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(buttons, text="Save", command=self._accept).pack(side="right", padx=(0, 8))
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def _accept(self) -> None:
        def unwrap(value: str) -> str:
            start = value.rfind("[")
            end = value.rfind("]")
            return value[start + 1:end] if start >= 0 and end > start else value
        url = self.url_var.get().strip()
        if not url:
            messagebox.showerror("Track reference", "Exact reference URL is required.")
            return
        self.result = {
            "trackId": unwrap(self.track_var.get()),
            "sourceId": unwrap(self.source_var.get()),
            "referenceUrl": url,
        }
        self.destroy()

    def show(self) -> dict | None:
        self.wait_window()
        return self.result

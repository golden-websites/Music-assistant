"""Main application window."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
import threading

from music_assistant.i18n import t
from music_assistant.core.archive_manager import ArchiveManager
from music_assistant.core.content_service import quality_issues
from music_assistant.core.spotify_service import SpotifyArtworkError, fetch_spotify_artwork
from music_assistant.ui.dashboard import Dashboard
from music_assistant.ui.collection_view import CollectionView
from music_assistant.ui.editors import PlaylistEditor, TrackEditor, TrackSourceEditor


class MainWindow(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(t("app_title"))
        self.geometry("1120x720")
        self.minsize(900, 620)
        self.manager = ArchiveManager()
        self.pages: dict[str, ttk.Frame] = {}
        self._configure_style()
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self._build_sidebar()
        self.content = ttk.Frame(self)
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.rowconfigure(0, weight=1)
        self.content.columnconfigure(0, weight=1)
        self.status = ttk.Label(self, text="No archive connected", anchor="w")
        self.status.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Sidebar.TFrame", background="#172033")
        style.configure("Sidebar.TButton", background="#172033", foreground="white", borderwidth=0)
        style.configure("Title.TLabel", font=("TkDefaultFont", 22, "bold"))
        style.configure("Metric.TLabel", font=("TkDefaultFont", 28, "bold"))
        style.configure("Card.TFrame", relief="groove")

    def _build_sidebar(self) -> None:
        sidebar = ttk.Frame(self, style="Sidebar.TFrame", padding=12)
        sidebar.grid(row=0, column=0, sticky="ns")
        ttk.Label(sidebar, text=t("app_title"), foreground="white", background="#172033",
                  font=("TkDefaultFont", 16, "bold")).pack(pady=(8, 24))
        sections = (
            ("dashboard", t("dashboard")),
            ("tracks", t("tracks")),
            ("artists", t("artists")),
            ("playlists", t("playlists")),
            ("sources", t("sources")),
            ("categories", t("categories")),
            ("quality", t("quality")),
            ("settings", t("settings")),
        )
        for key, label in sections:
            button = ttk.Button(sidebar, text=label, style="Sidebar.TButton",
                                command=lambda k=key: self.show(k))
            button.pack(fill="x", pady=3)

    def show(self, key: str) -> None:
        if key not in self.pages:
            self.pages[key] = self._build_page(key)
        for page in self.pages.values():
            page.grid_remove()
        self.pages[key].grid(row=0, column=0, sticky="nsew")
        if key == "dashboard" and hasattr(self.pages[key], "refresh"):
            self.pages[key].refresh()

    def _build_page(self, key: str) -> ttk.Frame:
        if key == "dashboard":
            return Dashboard(self.content, self)
        if key == "tracks":
            return TracksView(self.content, self)
        if key == "artists":
            return HumanCollectionView(
                self.content, self, t("artists"), "artists",
                (("name", "Name"), ("spotifyUrl", "Spotify"), ("websiteUrl", "Website")),
                (("name", "Name", "text"), ("spotifyUrl", "Spotify URL", "text"),
                 ("websiteUrl", "Website URL", "text")),
            )
        if key == "playlists":
            return PlaylistsView(self.content, self)
        if key == "sources":
            return SourcesView(self.content, self)
        if key == "categories":
            return CategoriesView(self.content, self)
        if key == "quality":
            return QualityView(self.content, self)
        return SettingsView(self.content, self)

    def normalize_record(self, record: dict) -> dict:
        for key in ("artistIds", "languageIds", "genreIds", "moodIds", "trackIds"):
            if key in record:
                raw = record[key]
                if isinstance(raw, str):
                    record[key] = [x.strip() for x in raw.splitlines() if x.strip()]
        for key in ("cover", "spotifyUrl", "websiteUrl", "url", "owner"):
            if key in record and record[key] == "":
                record[key] = None
        return record

    def changed(self) -> None:
        self.manager.mark_dirty()
        self.status.configure(text=f"{self.manager.path or 'Unsaved archive'} — unsaved changes")
        quality = self.pages.get("quality")
        if quality and hasattr(quality, "refresh"):
            quality.refresh()
        dashboard = self.pages.get("dashboard")
        if dashboard and hasattr(dashboard, "refresh"):
            dashboard.refresh()

    def cleanup_relationships(self, collection: str, record: dict) -> list[str]:
        """Remove references affected by deleting a record and report what changed."""
        record_id = record.get("id")
        affected: list[str] = []
        if collection == "tracks":
            for row in self.manager.data.get("trackSources", []):
                if row.get("trackId") == record_id:
                    affected.append(f"trackSource {row.get('sourceId')}")
            self.manager.data["trackSources"] = [
                row for row in self.manager.data.get("trackSources", [])
                if row.get("trackId") != record_id
            ]
            for playlist in self.manager.data.get("playlists", []):
                ids = playlist.get("trackIds", [])
                if record_id in ids:
                    playlist["trackIds"] = [value for value in ids if value != record_id]
                    affected.append(f"playlist {playlist.get('id')}")
        elif collection == "artists":
            for track in self.manager.data.get("tracks", []):
                ids = track.get("artistIds", [])
                if record_id in ids:
                    track["artistIds"] = [value for value in ids if value != record_id]
                    affected.append(f"track {track.get('id')}")
        elif collection == "sources":
            for row in self.manager.data.get("trackSources", []):
                if row.get("sourceId") == record_id:
                    affected.append(f"trackSource for {row.get('trackId')}")
            self.manager.data["trackSources"] = [
                row for row in self.manager.data.get("trackSources", [])
                if row.get("sourceId") != record_id
            ]
        elif collection in ("languages", "genres", "moods"):
            field = f"{collection[:-1]}Ids" if collection != "languages" else "languageIds"
            for track in self.manager.data.get("tracks", []):
                ids = track.get(field, [])
                if record_id in ids:
                    track[field] = [value for value in ids if value != record_id]
                    affected.append(f"track {track.get('id')}")
        return affected

    def connect(self) -> None:
        if self.manager.dirty and not messagebox.askyesno(
            "Unsaved changes", "Discard unsaved changes and connect another archive?"
        ):
            return
        directory = filedialog.askdirectory(title=t("select_directory"))
        if not directory:
            return
        candidates = ArchiveManager.discover(Path(directory))
        if not candidates:
            messagebox.showerror("Music Assistant", "No supported archive.json was found.")
            return
        path = candidates[0]
        if len(candidates) > 1:
            path = tk.StringVar()
            path = filedialog.askopenfilename(
                initialdir=directory, title="Select archive JSON",
                filetypes=[("JSON", "*.json")],
            )
            if not path:
                return
            path = Path(path)
        try:
            self.manager.load(Path(path))
        except Exception as exc:
            messagebox.showerror("Music Assistant", f"Could not load archive:\n{exc}")
            return
        self.status.configure(text=f"{t('connected')}: {path}")
        for key, page in list(self.pages.items()):
            page.destroy()
            del self.pages[key]
        self.show("dashboard")
        messagebox.showinfo("Music Assistant", "Archive connected successfully.")

    def save(self) -> None:
        if not self.manager.path:
            messagebox.showinfo("Music Assistant", "Connect an archive before saving.")
            return
        try:
            self.manager.save()
        except Exception as exc:
            messagebox.showerror("Music Assistant", f"Save failed:\n{exc}")
            return
        self.status.configure(text=f"{t('connected')}: {self.manager.path}")
        messagebox.showinfo("Music Assistant", "Archive saved. A timestamped backup was created.")

    def fetch_missing_covers(self) -> None:
        tracks = [
            track for track in self.manager.data.get("tracks", [])
            if track.get("spotifyUrl") and not track.get("cover")
        ]
        if not tracks:
            messagebox.showinfo("Spotify artwork", "No tracks are missing Spotify artwork.")
            return
        progress = tk.Toplevel(self)
        progress.title("Fetching Missing Spotify Covers")
        progress.transient(self)
        progress.grab_set()
        label = ttk.Label(progress, text=f"0 of {len(tracks)} tracks")
        label.pack(padx=24, pady=(18, 8))
        bar = ttk.Progressbar(progress, maximum=len(tracks))
        bar.pack(fill="x", padx=24, pady=(0, 18))

        def worker() -> None:
            success = 0
            failures = []
            for index, track in enumerate(tracks, start=1):
                try:
                    cover = fetch_spotify_artwork(track["spotifyUrl"])
                    track["cover"] = cover
                    success += 1
                except (SpotifyArtworkError, OSError) as exc:
                    failures.append(f"{track.get('title', track.get('id'))}: {exc}")
                self.after(0, lambda i=index: (bar.configure(value=i), label.configure(
                    text=f"{i} of {len(tracks)} tracks"
                )))
            self.after(0, lambda: self._finish_cover_fetch(progress, success, failures))

        threading.Thread(target=worker, daemon=True).start()

    def _finish_cover_fetch(self, progress: tk.Toplevel, success: int, failures: list[str]) -> None:
        progress.destroy()
        if success:
            self.manager.mark_dirty()
            self.status.configure(text=f"{self.manager.path or 'Archive'} — unsaved changes")
        message = f"Updated {success} of {success + len(failures)} tracks."
        if failures:
            message += "\n\n" + "\n".join(failures[:10])
        messagebox.showinfo("Spotify artwork", message)
        if "dashboard" in self.pages:
            self.pages["dashboard"].refresh()

    def _close(self) -> None:
        if self.manager.dirty and not messagebox.askyesno(
            "Unsaved changes", "Discard unsaved changes and exit?"
        ):
            return
        self.destroy()


class CategoriesView(ttk.Frame):
    def __init__(self, parent: tk.Misc, app: MainWindow) -> None:
        super().__init__(parent, padding=24)
        self.app = app
        ttk.Label(self, text=t("categories"), style="Title.TLabel").pack(anchor="w")
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, pady=(18, 0))
        self.views = []
        for collection, label in (("languages", "Languages"), ("genres", "Genres"), ("moods", "Moods")):
            view = HumanCollectionView(
                tabs, app, label, collection,
                (("name", "Name"),),
                (("name", "Name", "text"),),
            )
            tabs.add(view, text=label)
            self.views.append(view)


class HumanCollectionView(CollectionView):
    def add(self) -> None:
        from music_assistant.core.content_service import next_id
        from music_assistant.ui.dialogs import RecordDialog
        dialog = RecordDialog(self, f"Add {self.collection}", list(self.fields))
        values = dialog.show()
        if values is None:
            return
        name = str(values.get("name", "")).strip()
        if not name:
            messagebox.showerror("Music Assistant", "Name is required.")
            return
        if any(str(row.get("name", "")).strip().casefold() == name.casefold() for row in self.rows()):
            messagebox.showerror("Music Assistant", "A record with this name already exists.")
            return
        record = {"id": next_id(self.collection[:-1].lower(), self.rows(), values.get("name", "")),
                  **self.app.normalize_record(values)}
        self.rows().append(record)
        self.app.changed()
        self.refresh()

    def edit(self) -> None:
        record = self.selected()
        if not record:
            messagebox.showinfo("Music Assistant", "Select a record first.")
            return
        from music_assistant.ui.dialogs import RecordDialog
        dialog = RecordDialog(self, f"Edit {self.collection}", list(self.fields), record)
        values = dialog.show()
        if values is None:
            return
        name = str(values.get("name", "")).strip()
        if not name:
            messagebox.showerror("Music Assistant", "Name is required.")
            return
        if any(row is not record and str(row.get("name", "")).strip().casefold() == name.casefold()
               for row in self.rows()):
            messagebox.showerror("Music Assistant", "A record with this name already exists.")
            return
        record.update(self.app.normalize_record(values))
        self.app.changed()
        self.refresh()


class TracksView(CollectionView):
    def __init__(self, parent: tk.Misc, app: MainWindow) -> None:
        super().__init__(
            parent, app, t("tracks"), "tracks",
            (("title", "Title"), ("artists", "Artists"), ("genres", "Genres"),
             ("moods", "Moods"), ("spotifyUrl", "Spotify"), ("cover", "Artwork")),
            (),
        )
        ttk.Button(self.winfo_children()[0], text="Fetch Missing Covers",
                   command=app.fetch_missing_covers).pack(side="right", padx=(8, 0))

    def refresh(self) -> None:
        needle = self.search.get().casefold()
        for item in self.tree.get_children():
            self.tree.delete(item)
        artists = {str(row["id"]): str(row.get("name") or "") for row in self.app.manager.data.get("artists", [])}
        genres = {str(row["id"]): str(row.get("name") or "") for row in self.app.manager.data.get("genres", [])}
        moods = {str(row["id"]): str(row.get("name") or "") for row in self.app.manager.data.get("moods", [])}
        for row in self.rows():
            values = (
                row.get("title", ""),
                ", ".join(artists.get(str(x), str(x)) for x in row.get("artistIds", [])),
                ", ".join(genres.get(str(x), str(x)) for x in row.get("genreIds", [])),
                ", ".join(moods.get(str(x), str(x)) for x in row.get("moodIds", [])),
                row.get("spotifyUrl") or "",
                "Yes" if row.get("cover") else "Missing",
            )
            if needle and needle not in " ".join(map(str, values)).casefold():
                continue
            self.tree.insert("", "end", iid=self.row_key(row), values=values)

    def add(self) -> None:
        dialog = TrackEditor(self, self.app)
        values = dialog.show()
        if values is None:
            return
        from music_assistant.core.content_service import next_id
        record = {"id": next_id("track", self.rows(), values["title"]), **values}
        self.rows().append(record)
        self.app.changed()
        self.refresh()

    def edit(self) -> None:
        record = self.selected()
        if not record:
            messagebox.showinfo("Music Assistant", "Select a track first.")
            return
        dialog = TrackEditor(self, self.app, record)
        values = dialog.show()
        if values is None:
            return
        record.update(values)
        self.app.changed()
        self.refresh()


class PlaylistsView(CollectionView):
    def __init__(self, parent: tk.Misc, app: MainWindow) -> None:
        super().__init__(
            parent, app, t("playlists"), "playlists",
            (("name", "Name"), ("platform", "Platform"), ("owner", "Owner"),
             ("url", "Spotify URL"), ("trackCount", "Tracks")),
            (),
        )

    def refresh(self) -> None:
        needle = self.search.get().casefold()
        for item in self.tree.get_children():
            self.tree.delete(item)
        for row in self.rows():
            values = (row.get("name", ""), row.get("platform", ""), row.get("owner") or "",
                      row.get("url") or "", len(row.get("trackIds", [])))
            if needle and needle not in " ".join(map(str, values)).casefold():
                continue
            self.tree.insert("", "end", iid=self.row_key(row), values=values)

    def add(self) -> None:
        dialog = PlaylistEditor(self, self.app)
        values = dialog.show()
        if values is None:
            return
        from music_assistant.core.content_service import next_id
        record = {"id": next_id("playlist", self.rows(), values["name"]), **values}
        self.rows().append(record)
        self.app.changed()
        self.refresh()

    def edit(self) -> None:
        record = self.selected()
        if not record:
            messagebox.showinfo("Music Assistant", "Select a playlist first.")
            return
        dialog = PlaylistEditor(self, self.app, record)
        values = dialog.show()
        if values is None:
            return
        record.update(values)
        self.app.changed()
        self.refresh()


class SourcesView(ttk.Frame):
    def __init__(self, parent: tk.Misc, app: MainWindow) -> None:
        super().__init__(parent, padding=24)
        self.app = app
        ttk.Label(self, text=t("sources"), style="Title.TLabel").pack(anchor="w")
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, pady=(18, 0))
        sources = HumanCollectionView(
            tabs, app, "Sources", "sources",
            (("name", "Name"), ("type", "Type"), ("url", "URL")),
            (("name", "Name", "text"), ("type", "Type", "text"),
             ("owner", "Owner", "text"), ("url", "URL", "text")),
        )
        references = TrackSourcesView(tabs, app)
        tabs.add(sources, text="Sources")
        tabs.add(references, text="Exact Track References")


class TrackSourcesView(CollectionView):
    def __init__(self, parent: tk.Misc, app: MainWindow) -> None:
        super().__init__(
            parent, app, "Exact Track References", "trackSources",
            (("track", "Track"), ("source", "Source"), ("referenceUrl", "Exact URL")),
            (),
        )

    def refresh(self) -> None:
        needle = self.search.get().casefold()
        for item in self.tree.get_children():
            self.tree.delete(item)
        tracks = {str(row["id"]): str(row.get("title") or "") for row in self.app.manager.data.get("tracks", [])}
        sources = {str(row["id"]): str(row.get("name") or "") for row in self.app.manager.data.get("sources", [])}
        for row in self.rows():
            values = (tracks.get(str(row.get("trackId")), str(row.get("trackId"))),
                      sources.get(str(row.get("sourceId")), str(row.get("sourceId"))),
                      row.get("referenceUrl") or "")
            if needle and needle not in " ".join(map(str, values)).casefold():
                continue
            self.tree.insert("", "end", iid=self.row_key(row), values=values)

    def add(self) -> None:
        dialog = TrackSourceEditor(self, self.app)
        values = dialog.show()
        if values is None:
            return
        duplicate = any(
            row.get("trackId") == values["trackId"]
            and row.get("sourceId") == values["sourceId"]
            and row.get("referenceUrl") == values["referenceUrl"]
            for row in self.rows()
        )
        if duplicate:
            messagebox.showerror("Track reference", "This track-source reference already exists.")
            return
        self.rows().append(values)
        self.app.changed()
        self.refresh()

    def edit(self) -> None:
        record = self.selected()
        if not record:
            messagebox.showinfo("Music Assistant", "Select a reference first.")
            return
        dialog = TrackSourceEditor(self, self.app, record)
        values = dialog.show()
        if values is None:
            return
        record.update(values)
        self.app.changed()
        self.refresh()


class QualityView(ttk.Frame):
    def __init__(self, parent: tk.Misc, app: MainWindow) -> None:
        super().__init__(parent, padding=24)
        self.app = app
        ttk.Label(self, text=t("quality"), style="Title.TLabel").pack(anchor="w")
        columns = ("level", "record", "message")
        self.tree = ttk.Treeview(self, columns=columns, show="headings")
        for key in columns:
            self.tree.heading(key, text=key.title())
            self.tree.column(key, width=180)
        self.tree.pack(fill="both", expand=True, pady=(18, 0))
        ttk.Button(self, text=t("refresh"), command=self.refresh).pack(anchor="e", pady=(8, 0))
        self.refresh()

    def refresh(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)
        for issue in quality_issues(self.app.manager.data):
            self.tree.insert("", "end", values=(issue["level"], issue["record"], issue["message"]))


class SettingsView(ttk.Frame):
    def __init__(self, parent: tk.Misc, app: MainWindow) -> None:
        super().__init__(parent, padding=24)
        self.app = app
        ttk.Label(self, text=t("settings"), style="Title.TLabel").pack(anchor="w")
        ttk.Label(self, text=t("connected"), font=("TkDefaultFont", 12, "bold")).pack(anchor="w", pady=(24, 6))
        ttk.Label(self, text=str(app.manager.path or "Not connected"), wraplength=800).pack(anchor="w")
        ttk.Button(self, text=t("select_directory"), command=app.connect).pack(anchor="w", pady=(18, 8))
        ttk.Button(self, text=t("save"), command=app.save).pack(anchor="w")

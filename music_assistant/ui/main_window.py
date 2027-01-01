"""Main application window."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

from music_assistant.i18n import t
from music_assistant.core.archive_manager import ArchiveManager
from music_assistant.core.content_service import quality_issues
from music_assistant.ui.dashboard import Dashboard
from music_assistant.ui.collection_view import CollectionView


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
            return CollectionView(
                self.content, self, t("tracks"), "tracks",
                (("id", "ID"), ("title", "Title"), ("artistIds", "Artists"),
                 ("genreIds", "Genres"), ("spotifyUrl", "Spotify")),
                (("id", "ID", "text"), ("title", "Title", "text"),
                 ("artistIds", "Artist IDs (one per line)", "multi"),
                 ("languageIds", "Language IDs (one per line)", "multi"),
                 ("genreIds", "Genre IDs (one per line)", "multi"),
                 ("moodIds", "Mood IDs (one per line)", "multi"),
                 ("cover", "Cover URL", "text"), ("spotifyUrl", "Spotify URL", "text")),
            )
        if key == "artists":
            return CollectionView(
                self.content, self, t("artists"), "artists",
                (("id", "ID"), ("name", "Name"), ("spotifyUrl", "Spotify"), ("websiteUrl", "Website")),
                (("id", "ID", "text"), ("name", "Name", "text"),
                 ("spotifyUrl", "Spotify URL", "text"), ("websiteUrl", "Website URL", "text")),
            )
        if key == "playlists":
            return CollectionView(
                self.content, self, t("playlists"), "playlists",
                (("id", "ID"), ("name", "Name"), ("platform", "Platform"), ("trackIds", "Tracks")),
                (("id", "ID", "text"), ("name", "Name", "text"),
                 ("platform", "Platform", "text"), ("owner", "Owner", "text"),
                 ("url", "External URL", "text"), ("trackIds", "Track IDs", "multi")),
            )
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
            view = CollectionView(
                tabs, app, label, collection,
                (("id", "ID"), ("name", "Name")),
                (("id", "ID", "text"), ("name", "Name", "text")),
            )
            tabs.add(view, text=label)
            self.views.append(view)


class SourcesView(ttk.Frame):
    def __init__(self, parent: tk.Misc, app: MainWindow) -> None:
        super().__init__(parent, padding=24)
        self.app = app
        ttk.Label(self, text=t("sources"), style="Title.TLabel").pack(anchor="w")
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, pady=(18, 0))
        sources = CollectionView(
            tabs, app, "Sources", "sources",
            (("id", "ID"), ("name", "Name"), ("type", "Type"), ("url", "URL")),
            (("id", "ID", "text"), ("name", "Name", "text"), ("type", "Type", "text"),
             ("owner", "Owner", "text"), ("url", "URL", "text")),
        )
        references = CollectionView(
            tabs, app, "Exact Track References", "trackSources",
            (("trackId", "Track ID"), ("sourceId", "Source ID"), ("referenceUrl", "Exact URL")),
            (("trackId", "Track ID", "text"), ("sourceId", "Source ID", "text"),
             ("referenceUrl", "Exact Reference URL", "text")),
        )
        tabs.add(sources, text="Sources")
        tabs.add(references, text="Exact Track References")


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

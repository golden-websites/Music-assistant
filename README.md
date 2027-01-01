# Music Assistant

Music Assistant is an offline-first Tkinter desktop application for safely managing the
JSON archive used by the [Music website](https://github.com/golden-websites/Music).
It is a content-management tool, not a music player or downloader.

## Requirements

- Python 3.10 or newer
- Tkinter
- Ubuntu/Linux, macOS, or Windows

Ubuntu:

```bash
sudo apt update
sudo apt install python3-tk
```

No pip dependencies are required.

## Run

From this repository:

```bash
python3 run.py
```

## Connect the website

1. Open **Settings**.
2. Choose **Select Music Website Directory**.
3. Select the local checkout of the Music website.
4. Choose the archive if more than one supported JSON file is found.
5. Edit records and choose **Save**.

The app discovers JSON files containing the supported top-level Music Archive
collections. The selected file path is shown in Settings. It is never assumed from
repository location.

## Data compatibility

The supported schema is the public Music website's `schemaVersion: "1.0.0"`
contract in `data/archive.json`. Required top-level collections are:

`tracks`, `artists`, `languages`, `genres`, `moods`, `sources`,
`trackSources`, and `playlists`.

Stable lowercase IDs and cross-collection relationships are preserved and
validated. Existing unknown fields are retained when records are edited.
The app does not infer genres, moods, or languages.

Track-source references distinguish a general source (such as a Telegram channel)
from an exact post URL. Exact references belong in `trackSources`.

## Safety

- JSON is structurally and relationally validated before every save.
- Existing files receive a timestamped backup in `.backups/`.
- Saves use UTF-8 and atomic replacement.
- Unsaved changes require confirmation before exit.
- Deletions require confirmation.
- Invalid URLs and broken relationships are reported.

Backups are plain JSON copies and can be restored by copying a desired `.bak`
file over `archive.json` after closing the app.

## Features

- Dashboard metrics
- Track, artist, playlist, source, and category tables
- Human-readable track, artist, category, source, and track-reference editors
- Searchable multi-select relationship controls
- Playlist editor with searchable track picker, reordering, and artwork indicators
- Spotify oEmbed artwork lookup for individual tracks and missing-cover bulk updates
- Manual cover URL editing without automatic overwrites
- Content quality report
- Directory-based website connection
- Safe save workflow
- UTF-8/Persian text preservation

The exact track-source relationship editor is available through the
`trackSources` JSON collection for now; the UI is intentionally conservative
about schema fields until the website publishes a formal field contract.

## Development

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q music_assistant run.py
```

Tests use temporary files and never modify the website repository.

## Known limitations

- Tkinter is the only GUI dependency.
- The UI uses generic collection editors rather than drag-and-drop playlist
  reordering.
- Large archives are loaded entirely in memory, which is appropriate for this
  lightweight static JSON archive.
- Direct source attachment editing is represented conservatively and should
  be extended with richer selection controls when needed.

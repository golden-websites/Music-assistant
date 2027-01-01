"""Application entry point."""

from __future__ import annotations

from music_assistant.ui.main_window import MainWindow


def main() -> None:
    app = MainWindow()
    app.show("dashboard")
    app.mainloop()


if __name__ == "__main__":
    main()

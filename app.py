"""KekwTools — pywebview shell: the UI lives in ui/index.html, the work in core.py."""
from __future__ import annotations

import sys
import threading
from pathlib import Path

import webview

import core


def resource(rel: str) -> str:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    return str(base / rel)


class Api:
    def __init__(self) -> None:
        self._window: webview.Window | None = None
        self._busy = False

    def pick_folder(self) -> str | None:
        res = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        return res[0] if res else None

    def count(self, folder: str, source: str) -> int:
        try:
            return len(core.list_images(folder, source))
        except Exception:
            return -1

    def _progress(self, i: int, n: int, name: str) -> None:
        self._window.evaluate_js(f"onProgress({i},{n},{name!r})")

    def _run(self, job) -> None:
        def worker():
            try:
                rep = job()
                msg = f"Done: {rep.done}" + (f", skipped {rep.skipped}" if rep.skipped else "")
                if rep.errors:
                    msg += f", {len(rep.errors)} failed:\n" + "\n".join(rep.errors[:10])
            except Exception as e:
                msg = f"Error: {e}"
            self._busy = False
            self._window.evaluate_js(f"onFinished({msg!r})")

        self._busy = True
        threading.Thread(target=worker, daemon=True).start()

    def convert(self, src: str, source: str, target: str, dst: str, delete: bool) -> bool:
        if self._busy:
            return False
        self._run(lambda: core.convert(src, source, target, dst, delete, self._progress))
        return True

    def resize(self, src: str, source: str, height: int | None, width: int | None) -> bool:
        if self._busy:
            return False
        self._run(lambda: core.resize(src, source, height or None, width or None, self._progress))
        return True


def main() -> None:
    api = Api()
    api._window = webview.create_window(
        "KekwTools", resource("ui/index.html"), js_api=api,
        width=420, height=310, resizable=False, background_color="#121212",
    )
    webview.start()


if __name__ == "__main__":
    main()

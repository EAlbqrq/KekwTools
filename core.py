"""Batch image convert / resize. No UI code here so it can be tested on its own."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from PIL import Image, ImageOps, UnidentifiedImageError

# What "x" can be in the source dropdown -> file extensions it matches.
SOURCE_FILTERS: dict[str, tuple[str, ...]] = {
    "images": (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".ico", ".avif"),
    "png": (".png",),
    "jpeg": (".jpg", ".jpeg"),
    "webp": (".webp",),
}

# Target formats -> (Pillow format name, file extension).
TARGETS: dict[str, tuple[str, str]] = {
    "png": ("PNG", ".png"),
    "jpeg": ("JPEG", ".jpg"),
    "webp": ("WEBP", ".webp"),
    "ico": ("ICO", ".ico"),
}

JPEG_QUALITY = 92
WEBP_QUALITY = 90
ICO_MAX = 256  # the ICO format cannot hold anything larger

Progress = Callable[[int, int, str], None]


@dataclass
class Report:
    done: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)


def list_images(folder: str | Path, source: str) -> list[Path]:
    """Files directly inside `folder` (not subfolders) matching the source filter."""
    exts = SOURCE_FILTERS[source]
    return sorted(p for p in Path(folder).iterdir() if p.is_file() and p.suffix.lower() in exts)


def _free_path(path: Path) -> Path:
    """`path`, or `name (1).ext`, `name (2).ext`... if it already exists."""
    if not path.exists():
        return path
    n = 1
    while True:
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        if not candidate.exists():
            return candidate
        n += 1


def _flatten(img: Image.Image) -> Image.Image:
    """JPEG has no alpha: put transparent images on white."""
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.getchannel("A"))
        return bg
    return img.convert("RGB")


def _save(img: Image.Image, path: Path, fmt: str) -> None:
    if fmt == "JPEG":
        _flatten(img).save(path, "JPEG", quality=JPEG_QUALITY, optimize=True)
    elif fmt == "WEBP":
        img.save(path, "WEBP", quality=WEBP_QUALITY)
    elif fmt == "ICO":
        img = img.convert("RGBA")
        if max(img.size) > ICO_MAX:
            img.thumbnail((ICO_MAX, ICO_MAX), Image.LANCZOS)
        # Icons are square: centre non-square images on a transparent canvas.
        side = max(img.size)
        canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        canvas.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
        sizes = [(s, s) for s in (16, 32, 48, 64, 128, 256) if s <= side] or [(side, side)]
        canvas.save(path, "ICO", sizes=sizes)
    else:
        if img.mode not in ("RGB", "RGBA", "L", "LA", "P", "1", "I", "I;16"):
            img = img.convert("RGBA")
        img.save(path, fmt)


def _open(path: Path) -> Image.Image:
    img = Image.open(path)
    img = ImageOps.exif_transpose(img)  # phone photos: apply rotation before re-encoding
    img.load()
    return img


def _err(f: Path, e: Exception) -> str:
    if isinstance(e, UnidentifiedImageError):
        return f"{f.name}: not a readable image"
    return f"{f.name}: {e}"


def convert(src_dir: str, source: str, target: str, dst_dir: str,
            delete_originals: bool, progress: Progress | None = None) -> Report:
    fmt, ext = TARGETS[target]
    src, dst = Path(src_dir), Path(dst_dir)
    dst.mkdir(parents=True, exist_ok=True)
    same_folder = src.resolve() == dst.resolve()
    files = list_images(src, source)
    rep = Report()

    for i, f in enumerate(files, 1):
        if progress:
            progress(i, len(files), f.name)
        # Already the target format and staying in place: nothing to do.
        if same_folder and f.suffix.lower() in SOURCE_FILTERS.get(target, (ext,)):
            rep.skipped += 1
            continue
        try:
            with _open(f) as img:
                out = _free_path(dst / (f.stem + ext))
                _save(img, out, fmt)
            rep.done += 1
            if delete_originals and out.resolve() != f.resolve():
                f.unlink()
        except Exception as e:  # one bad file must not stop the batch
            rep.errors.append(_err(f, e))
    return rep


def target_size(orig: tuple[int, int], height: int | None, width: int | None) -> tuple[int, int]:
    """(w, h) to resize to. A missing dimension is computed from the original ratio."""
    ow, oh = orig
    if height and width:
        return width, height
    if height:
        return max(1, round(ow * height / oh)), height
    if width:
        return width, max(1, round(oh * width / ow))
    raise ValueError("Give a height, a width, or both.")


def resize(src_dir: str, source: str, height: int | None, width: int | None,
           progress: Progress | None = None) -> Report:
    """Resizes in place (overwrites the files), as in the mockup: it has no output folder."""
    files = list_images(src_dir, source)
    rep = Report()
    for i, f in enumerate(files, 1):
        if progress:
            progress(i, len(files), f.name)
        try:
            with Image.open(f) as raw:
                fmt = raw.format
                info = {k: raw.info[k] for k in ("icc_profile", "dpi") if k in raw.info}
                img = ImageOps.exif_transpose(raw)
                img.load()
            size = target_size(img.size, height, width)
            if size == img.size:
                rep.skipped += 1
                continue
            img = img.resize(size, Image.LANCZOS)
            tmp = f.with_name(f".{f.name}.tmp")
            if fmt == "JPEG":
                _flatten(img).save(tmp, "JPEG", quality=JPEG_QUALITY, optimize=True, **info)
            elif fmt == "ICO":
                _save(img, tmp, "ICO")
            else:
                img.save(tmp, fmt, **({"quality": WEBP_QUALITY} if fmt == "WEBP" else {}), **info)
            os.replace(tmp, f)  # only replace the original once the new file is fully written
            rep.done += 1
        except Exception as e:
            rep.errors.append(_err(f, e))
            tmp = f.with_name(f".{f.name}.tmp")
            if tmp.exists():
                tmp.unlink()
    return rep

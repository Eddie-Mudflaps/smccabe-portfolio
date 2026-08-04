#!/usr/bin/env python3
"""
============================================================
Media Processing Pipeline — Sean McCabe
============================================================
Renames, converts, compresses, and injects copyright
metadata into media files before archiving.

Usage:
  python3 process.py <file_or_directory> [options]

Examples:
  python3 process.py ~/Downloads/photo.jpg
  python3 process.py ~/Downloads/batch-folder/
  python3 process.py photo.jpg --category branding --desc logo-dark
  python3 process.py folder/ --dry-run

Requirements:
  pip install Pillow piexif rich click
  # Also needs: exiftool (install via apt: sudo apt install libimage-exiftool-perl)
============================================================
"""

import os
import sys
import hashlib
import shutil
import subprocess
import json
from pathlib import Path
from datetime import datetime

try:
    import click
    from PIL import Image
    import piexif
    from rich.console import Console
    from rich.table import Table
    from rich.progress import track
    from rich import print as rprint
except ImportError:
    print("Missing dependencies. Run: pip install Pillow piexif rich click")
    sys.exit(1)

console = Console()

# ============================================================
# CONFIGURATION — edit these to your preferences
# ============================================================

COPYRIGHT_OWNER = "Sean McCabe"
COPYRIGHT_YEAR  = datetime.now().year
COPYRIGHT_TEXT  = f"© {COPYRIGHT_YEAR} {COPYRIGHT_OWNER}. All Rights Reserved."
SITE_URL        = "https://smccabe-marketing.com"
ARTIST          = "Sean McCabe"

# Valid categories — anything not in this list gets flagged
VALID_CATEGORIES = [
    "portfolio",    # portfolio pieces, case studies
    "branding",     # logos, brand assets
    "synth",        # synthesizer project assets
    "dashboard",    # dashboard/IoT project assets
    "personal",     # personal photos, non-work
    "reference",    # reference images, mood board
    "video",        # video thumbnails and stills
    "document",     # document scans, PDFs as images
    "texture",      # textures, patterns for 3D work
    "icon",         # icons, UI elements
    "screenshot",   # screenshots
    "raw",          # unprocessed/unclassified (quarantine)
]

# Format rules: what to convert TO based on input type
FORMAT_RULES = {
    # Input ext  : output ext (None = keep as-is)
    ".jpg"   : ".webp",
    ".jpeg"  : ".webp",
    ".png"   : ".png",   # keep — may have transparency
    ".webp"  : ".webp",  # keep — already optimal
    ".svg"   : ".svg",   # never rasterize SVGs
    ".gif"   : ".webp",  # convert animated GIFs to webp
    ".tiff"  : ".webp",
    ".tif"   : ".webp",
    ".bmp"   : ".webp",
    ".heic"  : ".webp",
    ".heif"  : ".webp",
    # Videos — keep original format, don't convert
    ".mp4"   : ".mp4",
    ".mov"   : ".mov",
    ".webm"  : ".webm",
    ".avi"   : ".mp4",   # flag for manual conversion
}

# Compression quality settings (0-100)
QUALITY_SETTINGS = {
    ".webp": 85,    # high quality, very small size
    ".jpg":  88,
    ".jpeg": 88,
    ".png":  None,  # PNG uses lossless, skip quality
}

# File extensions to skip entirely
SKIP_EXTENSIONS = {".ds_store", ".thumbs.db", ".desktop", ".txt", ".md"}

# ============================================================

def generate_filename(original_path: Path, category: str, descriptor: str,
                      target_ext: str, version: int = 1) -> str:
    """Generate standardized filename."""
    date_str = datetime.now().strftime("%Y%m%d")
    # Sanitize descriptor: lowercase, hyphens only, no special chars
    clean_desc = descriptor.lower().strip()
    clean_desc = "".join(c if c.isalnum() or c == "-" else "-" for c in clean_desc)
    clean_desc = "-".join(filter(None, clean_desc.split("-")))  # remove empty segments
    version_str = f"v{version:02d}"
    return f"{date_str}_{category}_{clean_desc}_{version_str}{target_ext}"


def file_hash(path: Path) -> str:
    """Generate perceptual-ish hash for dedup (SHA256 of file content)."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def inject_metadata_exiftool(path: Path) -> bool:
    """Inject copyright metadata using exiftool (handles all formats)."""
    cmd = [
        "exiftool", "-overwrite_original",
        f"-Artist={ARTIST}",
        f"-Copyright={COPYRIGHT_TEXT}",
        f"-Rights={COPYRIGHT_TEXT}",
        f"-WebStatement={SITE_URL}",
        f"-Credit={ARTIST}",
        f"-Source={SITE_URL}",
        f"-XMP:Creator={ARTIST}",
        f"-XMP:Rights={COPYRIGHT_TEXT}",
        f"-XMP:WebStatement={SITE_URL}",
        str(path)
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return result.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return False


def inject_metadata_pillow(path: Path) -> bool:
    """Fallback metadata injection using Pillow + piexif (raster images only)."""
    try:
        img = Image.open(path)
        if img.format not in ("JPEG", "WEBP", "PNG"):
            return False

        # Build EXIF data
        exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}}

        artist_bytes = ARTIST.encode("utf-8")
        copyright_bytes = COPYRIGHT_TEXT.encode("utf-8")

        exif_dict["0th"][piexif.ImageIFD.Artist] = artist_bytes
        exif_dict["0th"][piexif.ImageIFD.Copyright] = copyright_bytes
        exif_dict["0th"][piexif.ImageIFD.ImageDescription] = f"smccabe-marketing.com".encode()

        exif_bytes = piexif.dump(exif_dict)

        # Re-save with metadata
        if path.suffix.lower() == ".png":
            from PIL.PngImagePlugin import PngInfo
            meta = PngInfo()
            meta.add_text("Artist", ARTIST)
            meta.add_text("Copyright", COPYRIGHT_TEXT)
            meta.add_text("Source", SITE_URL)
            img.save(path, pnginfo=meta, optimize=True)
        elif path.suffix.lower() in (".jpg", ".jpeg"):
            img.save(path, "JPEG", exif=exif_bytes, quality=88, optimize=True)
        elif path.suffix.lower() == ".webp":
            img.save(path, "WEBP", exif=exif_bytes, quality=85, method=6)

        return True
    except Exception as e:
        console.print(f"  [yellow]Metadata injection warning: {e}[/yellow]")
        return False


def convert_image(src: Path, dest: Path, target_ext: str) -> bool:
    """Convert and compress image to target format."""
    try:
        img = Image.open(src)

        # Convert RGBA to RGB if saving as JPEG
        if target_ext in (".jpg", ".jpeg") and img.mode in ("RGBA", "P"):
            background = Image.new("RGB", img.size, (255, 255, 255))
            if img.mode == "P":
                img = img.convert("RGBA")
            background.paste(img, mask=img.split()[3] if img.mode == "RGBA" else None)
            img = background

        quality = QUALITY_SETTINGS.get(target_ext)

        if target_ext == ".webp":
            img.save(dest, "WEBP", quality=quality or 85, method=6, lossless=False)
        elif target_ext in (".jpg", ".jpeg"):
            img.save(dest, "JPEG", quality=quality or 88, optimize=True, progressive=True)
        elif target_ext == ".png":
            img.save(dest, "PNG", optimize=True, compress_level=6)
        else:
            img.save(dest)

        return True
    except Exception as e:
        console.print(f"  [red]Conversion failed: {e}[/red]")
        return False


def process_file(
    src: Path,
    output_dir: Path,
    category: str,
    descriptor: str,
    dry_run: bool = False,
    version: int = 1,
) -> dict:
    """Process a single file through the full pipeline."""

    result = {
        "source": str(src),
        "status": "pending",
        "output": None,
        "original_size": src.stat().st_size,
        "final_size": None,
        "savings_pct": None,
        "metadata_ok": False,
        "notes": [],
    }

    ext = src.suffix.lower()

    # Skip unwanted files
    if ext in SKIP_EXTENSIONS or src.name.startswith("."):
        result["status"] = "skipped"
        result["notes"].append("Hidden or skip-listed file")
        return result

    # Check category
    if category not in VALID_CATEGORIES:
        result["status"] = "flagged"
        result["notes"].append(f"Unknown category '{category}'. Valid: {', '.join(VALID_CATEGORIES)}")
        return result

    # Determine target format
    target_ext = FORMAT_RULES.get(ext, ext)
    if target_ext is None:
        target_ext = ext

    # Generate output filename
    output_filename = generate_filename(src, category, descriptor, target_ext, version)
    dest = output_dir / output_filename

    # Handle version conflicts
    v = version
    while dest.exists() and not dry_run:
        v += 1
        output_filename = generate_filename(src, category, descriptor, target_ext, v)
        dest = output_dir / output_filename

    result["output"] = str(dest)

    if dry_run:
        result["status"] = "dry-run"
        result["notes"].append(f"Would create: {output_filename}")
        return result

    # SVGs and videos: copy without conversion
    if ext == ".svg" or target_ext in (".mp4", ".mov", ".webm", ".avi"):
        shutil.copy2(src, dest)
        result["notes"].append("Copied without conversion (SVG or video)")
    else:
        # Convert/compress image
        if not convert_image(src, dest, target_ext):
            result["status"] = "failed"
            return result

    # Inject metadata (try exiftool first, fall back to Pillow)
    if dest.suffix.lower() not in (".svg",):
        meta_ok = inject_metadata_exiftool(dest)
        if not meta_ok:
            meta_ok = inject_metadata_pillow(dest)
        result["metadata_ok"] = meta_ok
        if not meta_ok:
            result["notes"].append("Metadata injection failed — install exiftool for best results")

    # Size comparison
    final_size = dest.stat().st_size
    result["final_size"] = final_size
    if result["original_size"] > 0:
        savings = (1 - final_size / result["original_size"]) * 100
        result["savings_pct"] = round(savings, 1)

    result["status"] = "ok"
    return result


@click.command()
@click.argument("input_path", type=click.Path(exists=True))
@click.option("--output", "-o", default="./processed", show_default=True,
              help="Output directory for processed files")
@click.option("--category", "-c", default=None,
              help=f"Asset category. Options: {', '.join(VALID_CATEGORIES)}")
@click.option("--desc", "-d", default=None,
              help="Short descriptor (e.g. 'hero-banner', 'logo-dark')")
@click.option("--dry-run", is_flag=True, default=False,
              help="Preview what would happen without writing files")
@click.option("--version", "-v", default=1, show_default=True,
              help="Starting version number")
def main(input_path, output, category, desc, dry_run, version):
    """
    Process media files: rename, convert, compress, inject copyright metadata.

    INPUT_PATH can be a single file or a directory.
    """
    input_path = Path(input_path)
    output_dir = Path(output)

    if not dry_run:
        output_dir.mkdir(parents=True, exist_ok=True)

    # Collect files
    if input_path.is_file():
        files = [input_path]
    else:
        files = [f for f in input_path.rglob("*") if f.is_file()]
        files = [f for f in files if f.suffix.lower() not in SKIP_EXTENSIONS]

    console.print(f"\n[bold cyan]Media Processing Pipeline[/bold cyan]")
    console.print(f"Input:    [green]{input_path}[/green]")
    console.print(f"Output:   [green]{output_dir}[/green]")
    console.print(f"Files:    [yellow]{len(files)}[/yellow]")
    if dry_run:
        console.print(f"[bold yellow]DRY RUN — no files will be written[/bold yellow]")
    console.print()

    # For batch processing without --category/--desc, prompt per file
    results = []
    for f in files:
        ext = f.suffix.lower()
        if ext in SKIP_EXTENSIONS or f.name.startswith("."):
            continue

        file_category = category
        file_desc = desc

        # Prompt if not provided
        if not file_category:
            console.print(f"\n[bold]File:[/bold] {f.name}")
            console.print(f"Categories: {', '.join(VALID_CATEGORIES)}")
            file_category = click.prompt("  Category", default="raw")

        if not file_desc:
            # Auto-generate from original filename (strip date/version patterns)
            auto_desc = f.stem.lower()
            auto_desc = "".join(c if c.isalnum() or c == "-" else "-" for c in auto_desc)
            file_desc = click.prompt(f"  Descriptor", default=auto_desc[:40])

        result = process_file(f, output_dir, file_category, file_desc, dry_run, version)
        results.append(result)

    # Print results table
    table = Table(title="Processing Results", show_header=True, header_style="bold magenta")
    table.add_column("File", style="cyan", max_width=35)
    table.add_column("Status", style="bold")
    table.add_column("Output", style="green", max_width=45)
    table.add_column("Savings", justify="right")
    table.add_column("Meta", justify="center")
    table.add_column("Notes", style="dim")

    for r in results:
        src_name = Path(r["source"]).name
        out_name = Path(r["output"]).name if r["output"] else "-"

        status_color = {
            "ok": "green", "failed": "red", "skipped": "dim",
            "flagged": "yellow", "dry-run": "cyan", "pending": "white"
        }.get(r["status"], "white")

        savings = f"{r['savings_pct']}%" if r["savings_pct"] is not None else "-"
        meta = "✓" if r["metadata_ok"] else "·"
        notes = "; ".join(r["notes"]) if r["notes"] else ""

        table.add_row(
            src_name,
            f"[{status_color}]{r['status']}[/{status_color}]",
            out_name,
            savings,
            meta,
            notes[:60]
        )

    console.print(table)

    # Summary
    ok = sum(1 for r in results if r["status"] == "ok")
    total = len(results)
    console.print(f"\n[bold]Done:[/bold] {ok}/{total} files processed successfully")

    if not dry_run and ok > 0:
        console.print(f"Output directory: [green]{output_dir.resolve()}[/green]")
        console.print(f"\n[dim]Next: upload the processed/ folder to Immich via the web UI or CLI[/dim]")


if __name__ == "__main__":
    main()

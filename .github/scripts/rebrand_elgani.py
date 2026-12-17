#!/usr/bin/env python3
"""Rebrand the Elgani-derived application as Elgani while preserving upstream legal attribution."""
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {".git", ".gradle", ".idea", "build", ".kotlin"}
REPLACEMENTS = [
    ("ELGANI", "ELGANI"), ("Elgani", "Elgani"), ("elgani", "elgani"),
    ("EKM", "EKM"), ("ekm", "ekm"),
]
PRESERVE_MARKERS = ("Copyright", "@ZUANVFX01", "github.com/ZUANVFX01/")

def rewrite_text(path: Path) -> bool:
    try:
        raw = path.read_bytes()
        if b"\x00" in raw:
            return False
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    changed = False
    output = []
    for line in text.splitlines(keepends=True):
        if any(marker in line for marker in PRESERVE_MARKERS):
            output.append(line)
            continue
        updated = line
        for old, new in REPLACEMENTS:
            updated = updated.replace(old, new)
        changed |= updated != line
        output.append(updated)
    if changed:
        path.write_text("".join(output), encoding="utf-8", newline="")
    return changed

def rename_component(value: str) -> str:
    for old, new in REPLACEMENTS:
        value = value.replace(old, new)
    return value

changed_files = []
for current, dirs, files in os.walk(ROOT, topdown=False):
    base = Path(current)
    if any(part in SKIP_DIRS for part in base.relative_to(ROOT).parts):
        continue
    for filename in files:
        path = base / filename
        if rewrite_text(path):
            changed_files.append(str(path.relative_to(ROOT)))
        new_name = rename_component(filename)
        if new_name != filename:
            path.rename(path.with_name(new_name))
    for dirname in dirs:
        if dirname in SKIP_DIRS:
            continue
        old_path = base / dirname
        new_name = rename_component(dirname)
        if new_name != dirname and old_path.exists():
            old_path.rename(base / new_name)

gradle = ROOT / "app/build.gradle.kts"
if gradle.exists():
    value = gradle.read_text(encoding="utf-8")
    value = value.replace('namespace = "com.elgani.kernelmanager"', 'namespace = "com.elgani.kernelmanager"')
    value = value.replace('applicationId = "com.elgani.kernelmanager"', 'applicationId = "com.elgani.kernelmanager"')
    gradle.write_text(value, encoding="utf-8")
settings = ROOT / "settings.gradle.kts"
if settings.exists():
    value = settings.read_text(encoding="utf-8").replace('rootProject.name = "ElganiKernelManager"', 'rootProject.name = "ElganiKernelManager"')
    settings.write_text(value, encoding="utf-8")

remaining = []
for current, dirs, files in os.walk(ROOT):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    for filename in files:
        path = Path(current) / filename
        try:
            raw = path.read_bytes()
            if b"\x00" in raw:
                continue
            value = raw.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for token in ("com.elgani", "Elgani Kernel Manager", "ELGANI KERNEL MANAGER", "ElganiTheme", "ElganiSplashScreen", "elgani@"):
            if token in value or token in str(path.relative_to(ROOT)):
                remaining.append((str(path.relative_to(ROOT)), token))
if remaining:
    print("Remaining upstream attribution / unresolved tokens:", remaining[:50])
else:
    print("Elgani rebrand audit: no legacy product/package identifiers remain.")
print(f"Rebranded text files: {len(changed_files)}")

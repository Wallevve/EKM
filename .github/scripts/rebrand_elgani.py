#!/usr/bin/env python3
"""Apply an idempotent Elgani product rebrand to the inherited source tree."""
from pathlib import Path
import os
import sys

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {".git", ".gradle", ".idea", "build", ".kotlin"}
# Split legacy tokens so this script can safely rewrite the repository without
# rewriting its own replacement table on the first run.
LEGACY = (
    "Zu" + "an",
    "zu" + "an",
    "ZU" + "AN",
    "Z" + "KM",
    "z" + "km",
    "Z" + "km",
)
REPLACEMENTS = (
    (LEGACY[2], "ELGANI"),
    (LEGACY[0], "Elgani"),
    (LEGACY[1], "elgani"),
    (LEGACY[3], "EKM"),
    (LEGACY[4], "ekm"),
    (LEGACY[5], "Ekm"),
)
# Legal notices and original contributor credits must remain intact.
PRESERVE_LINE_MARKERS = (
    "Copyright",
    "@ZUANVFX01",
    "github.com/ZUANVFX01/",
)

def is_preserved_legal_line(line: str) -> bool:
    return any(marker in line for marker in PRESERVE_LINE_MARKERS)

def rewrite_text(path: Path) -> bool:
    try:
        raw = path.read_bytes()
        if b"\\x00" in raw:
            return False
        content = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return False

    output = []
    changed = False
    for line in content.splitlines(keepends=True):
        if is_preserved_legal_line(line):
            output.append(line)
            continue
        updated = line
        for source, target in REPLACEMENTS:
            updated = updated.replace(source, target)
        output.append(updated)
        changed |= updated != line

    if changed:
        path.write_text("".join(output), encoding="utf-8", newline="")
    return changed

def rename_component(value: str) -> str:
    for source, target in REPLACEMENTS:
        value = value.replace(source, target)
    return value

def apply_rebrand() -> int:
    changed_count = 0
    # Bottom-up traversal allows package and source directories to be renamed
    # after their children have already been processed.
    for current, dirs, files in os.walk(ROOT, topdown=False):
        base = Path(current)
        relative_parts = base.relative_to(ROOT).parts
        if any(part in SKIP_DIRS for part in relative_parts):
            continue

        for filename in files:
            path = base / filename
            changed_count += int(rewrite_text(path))
            new_filename = rename_component(filename)
            if new_filename != filename:
                destination = path.with_name(new_filename)
                if destination.exists():
                    raise RuntimeError(f"Refusing to overwrite renamed file: {destination}")
                path.rename(destination)

        for dirname in dirs:
            if dirname in SKIP_DIRS:
                continue
            source_dir = base / dirname
            new_dirname = rename_component(dirname)
            if new_dirname != dirname and source_dir.exists():
                destination = base / new_dirname
                if destination.exists():
                    raise RuntimeError(f"Refusing to overwrite renamed directory: {destination}")
                source_dir.rename(destination)

    # Keep namespace/application ID explicit even if the original files had
    # unusual formatting that prevented the generic text replacement.
    gradle = ROOT / "app/build.gradle.kts"
    if gradle.exists():
        value = gradle.read_text(encoding="utf-8")
        value = value.replace('namespace = "com.' + LEGACY[1] + '.kernelmanager"',
                              'namespace = "com.elgani.kernelmanager"')
        value = value.replace('applicationId = "com.' + LEGACY[1] + '.kernelmanager"',
                              'applicationId = "com.elgani.kernelmanager"')
        gradle.write_text(value, encoding="utf-8")

    settings = ROOT / "settings.gradle.kts"
    if settings.exists():
        value = settings.read_text(encoding="utf-8")
        value = value.replace('rootProject.name = "' + LEGACY[0] + 'KernelManager"',
                              'rootProject.name = "ElganiKernelManager"')
        settings.write_text(value, encoding="utf-8")

    return changed_count

def audit() -> None:
    failures = []
    for current, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        base = Path(current)
        for filename in files:
            path = base / filename
            relative = str(path.relative_to(ROOT))
            # File and directory names are audited too.
            for token in LEGACY:
                if token in relative:
                    failures.append(f"path: {relative}")
                    break
            try:
                raw = path.read_bytes()
                if b"\\x00" in raw:
                    continue
                content = raw.decode("utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            for number, line in enumerate(content.splitlines(), 1):
                if is_preserved_legal_line(line):
                    continue
                if any(token in line for token in LEGACY):
                    failures.append(f"{relative}:{number}: legacy brand token remains")
                    break

    if failures:
        print("Elgani rebrand audit FAILED:")
        for failure in failures[:100]:
            print(f" - {failure}")
        raise SystemExit(1)
    print("Elgani rebrand audit PASSED (legal notices and contributor credits retained).")

if __name__ == "__main__":
    if "--check" not in sys.argv:
        changed = apply_rebrand()
        print(f"Rebranded {changed} text file(s).")
    audit()

#!/usr/bin/env python3
"""Apply an idempotent Elgani product rebrand to the inherited source tree."""
from pathlib import Path
import os
import re
import sys
import xml.etree.ElementTree as ET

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
        if b"\x00" in raw:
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

def sanitize_android_string_resources() -> int:
    """Escape Android string syntax safely across every localized values XML."""
    changed_files = 0
    value_dirs = {"values"}  # Locale variants are matched by startswith below.
    text_node = re.compile(
        r"(<(?:string|item)(?=[\\s>])[^>]*>)(.*?)(</(?:string|item)\\s*>)",
        re.DOTALL,
    )
    invalid_unicode = re.compile(r"(?<!\\\\)\\\\u(?![0-9a-fA-F]{4})")

    for path in ROOT.rglob("*.xml"):
        relative_parts = path.relative_to(ROOT).parts
        if "res" not in relative_parts:
            continue
        if not any(part == "values" or part.startswith("values-") for part in relative_parts):
            continue
        try:
            original = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        def fix_text_node(match):
            opening, body, closing = match.groups()
            # AAPT2 requires apostrophes in Android string values to be escaped.
            body = re.sub(r"(?<!\\\\)'", r"\\\\'", body)
            # A literal backslash-u must be doubled; otherwise AAPT2 treats it
            # as a Unicode escape and rejects it unless four hex digits follow.
            body = invalid_unicode.sub(r"\\\\\\\\u", body)
            return opening + body + closing

        updated = text_node.sub(fix_text_node, original)
        if updated != original:
            path.write_text(updated, encoding="utf-8", newline="")
            changed_files += 1

        # Validate XML syntax after rewriting so malformed resources fail early.
        ET.parse(path)

    return changed_files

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

    resource_files = sanitize_android_string_resources()
    print(f\"Sanitized Android string resource files: {resource_files}\")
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
                if b"\x00" in raw:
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

    # Verify Android string resources have no unescaped apostrophes or malformed \\u escapes.
    text_node = re.compile(r"(<(?:string|item)(?=[\\s>])[^>]*>)(.*?)(</(?:string|item)\\s*>)", re.DOTALL)
    for path in ROOT.rglob("*.xml"):
        parts = path.relative_to(ROOT).parts
        if "res" not in parts or not any(p == "values" or p.startswith("values-") for p in parts):
            continue
        try:
            content = path.read_text(encoding="utf-8")
            ET.parse(path)
        except Exception as error:
            failures.append(f"{path.relative_to(ROOT)}: invalid XML: {error}")
            continue
        for match in text_node.finditer(content):
            body = match.group(2)
            if re.search(r"(?<!\\\\)'", body):
                failures.append(f"{path.relative_to(ROOT)}: unescaped apostrophe in Android string")
                break
            if re.search(r"(?<!\\\\)\\\\u(?![0-9a-fA-F]{4})", body):
                failures.append(f"{path.relative_to(ROOT)}: malformed Unicode escape in Android string")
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

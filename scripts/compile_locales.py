#!/usr/bin/env python3
"""
Vitre Locales - PO/POT Generator & Pure-Python MO Compiler
Exports built-in catalogs to standard GNU gettext .pot and .po files,
and compiles them into binary .mo files for Debian and local runtime without
requiring external gettext tools.
"""

import os
import sys
import struct
from pathlib import Path
from typing import Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_locales.catalogs import CATALOG


def escape_po_string(s: str) -> str:
    """Escapes special characters for .po format."""
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def generate_pot_file(pot_path: Path):
    """Generates the main translation template (.pot) from English catalog."""
    en_catalog = CATALOG.get("en", {})
    pot_path.parent.mkdir(parents=True, exist_ok=True)

    header = '''# SOME DESCRIPTIVE TITLE.
# Copyright (C) 2026 Artan Linux Core Team
# This file is distributed under the same license as the Vitre package.
# FIRST AUTHOR <dev@artanlinux.org>, 2026.
#
#, fuzzy
msgid ""
msgstr ""
"Project-Id-Version: vitre-desktop 1.0\\n"
"Report-Msgid-Bugs-To: dev@artanlinux.org\\n"
"POT-Creation-Date: 2026-09-11 00:00+0300\\n"
"PO-Revision-Date: YEAR-MO-DA HO:MI+ZONE\\n"
"Last-Translator: FULL NAME <EMAIL@ADDRESS>\\n"
"Language-Team: LANGUAGE <LL@li.org>\\n"
"Language: \\n"
"MIME-Version: 1.0\\n"
"Content-Type: text/plain; charset=UTF-8\\n"
"Content-Transfer-Encoding: 8bit\\n"

'''
    entries = []
    # Collect all unique English keys from all catalogs
    all_keys = set(en_catalog.keys())
    for lang, table in CATALOG.items():
        all_keys.update(table.keys())

    for key in sorted(all_keys):
        escaped = escape_po_string(key)
        entries.append(f'msgid "{escaped}"\nmsgstr ""\n')

    pot_path.write_text(header + "\n".join(entries), encoding="utf-8")
    print(f"[POT] Generated template: {pot_path} ({len(all_keys)} keys)")


def generate_po_file(lang: str, po_path: Path):
    """Generates or updates language-specific .po file."""
    po_path.parent.mkdir(parents=True, exist_ok=True)
    table = CATALOG.get(lang, {})
    all_keys = set(CATALOG.get("en", {}).keys())
    all_keys.update(table.keys())

    header = f'''# Vitre Desktop Environment - {lang.upper()} Translation
# Copyright (C) 2026 Artan Linux Core Team
# This file is distributed under the same license as the Vitre package.
#
msgid ""
msgstr ""
"Project-Id-Version: vitre-desktop 1.0\\n"
"Report-Msgid-Bugs-To: dev@artanlinux.org\\n"
"POT-Creation-Date: 2026-09-11 00:00+0300\\n"
"PO-Revision-Date: 2026-09-11 00:00+0300\\n"
"Last-Translator: Artan Linux Team <dev@artanlinux.org>\\n"
"Language-Team: {lang} <dev@artanlinux.org>\\n"
"Language: {lang}\\n"
"MIME-Version: 1.0\\n"
"Content-Type: text/plain; charset=UTF-8\\n"
"Content-Transfer-Encoding: 8bit\\n"

'''
    entries = []
    for key in sorted(all_keys):
        escaped_key = escape_po_string(key)
        trans = table.get(key, "")
        escaped_trans = escape_po_string(trans) if trans else ""
        entries.append(f'msgid "{escaped_key}"\nmsgstr "{escaped_trans}"\n')

    po_path.write_text(header + "\n".join(entries), encoding="utf-8")
    print(f"[PO] Generated {lang}.po: {po_path} ({len(entries)} keys)")


def unescape_po_string(s: str) -> str:
    """Unescapes standard PO escape characters without corrupting UTF-8."""
    res = []
    i = 0
    n = len(s)
    while i < n:
        if s[i] == "\\" and i + 1 < n:
            c = s[i + 1]
            if c == "n":
                res.append("\n")
            elif c == "t":
                res.append("\t")
            elif c == '"':
                res.append('"')
            elif c == "\\":
                res.append("\\")
            else:
                res.append(c)
            i += 2
        else:
            res.append(s[i])
            i += 1
    return "".join(res)


def parse_po_file(po_path: Path) -> Dict[str, str]:
    """Simple parser to extract msgid and msgstr pairs from a .po file."""
    messages = {}
    content = po_path.read_text(encoding="utf-8")

    current_id = None
    current_str = None
    in_msgid = False
    in_msgstr = False

    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue

        if line.startswith('msgid "'):
            if current_id is not None and current_str is not None:
                messages[current_id] = current_str
            current_id = unescape_po_string(line[7:-1])
            current_str = ""
            in_msgid = True
            in_msgstr = False
        elif line.startswith('msgstr "'):
            current_str = unescape_po_string(line[8:-1])
            in_msgid = False
            in_msgstr = True
        elif line.startswith('"') and line.endswith('"'):
            val = unescape_po_string(line[1:-1])
            if in_msgid:
                current_id += val
            elif in_msgstr:
                current_str += val

    if current_id is not None and current_str is not None:
        messages[current_id] = current_str

    if "" not in messages or "charset=" not in messages[""]:
        messages[""] = "Content-Type: text/plain; charset=UTF-8\n"

    return messages


def compile_po_to_mo(po_path: Path, mo_path: Path):
    """
    Pure Python GNU gettext binary (.mo) generator.
    Converts .po file to standard .mo format compatible with gettext.GNUTranslations.
    """
    messages = parse_po_file(po_path)
    # Ensure UTF-8 header is present
    if "" not in messages or "charset=" not in messages[""]:
        messages[""] = "Content-Type: text/plain; charset=UTF-8\n"

    valid_msgs = {k: v for k, v in messages.items() if v or k == ""}

    mo_path.parent.mkdir(parents=True, exist_ok=True)

    # Sort keys as required by gettext specification ("" will be index 0)
    keys = sorted(valid_msgs.keys())
    num_strings = len(keys)

    # Convert to UTF-8 bytes
    orig_bytes = [k.encode("utf-8") + b"\0" for k in keys]
    trans_bytes = [valid_msgs[k].encode("utf-8") + b"\0" for k in keys]

    # Header constants
    magic = 0x950412DE
    format_version = 0
    hash_table_size = 0
    hash_table_offset = 0

    header_size = 28
    table_size = 8 * num_strings  # (length, offset) for each entry
    orig_table_offset = header_size
    trans_table_offset = orig_table_offset + table_size
    strings_start_offset = trans_table_offset + table_size

    orig_entries: List[Tuple[int, int]] = []
    current_offset = strings_start_offset

    all_orig_data = b"".join(orig_bytes)
    offset_cursor = strings_start_offset
    for b_str in orig_bytes:
        length = len(b_str) - 1
        orig_entries.append((length, offset_cursor))
        offset_cursor += len(b_str)

    trans_entries: List[Tuple[int, int]] = []
    for b_str in trans_bytes:
        length = len(b_str) - 1
        trans_entries.append((length, offset_cursor))
        offset_cursor += len(b_str)

    # Build binary output
    output = bytearray()
    # Write header
    output.extend(
        struct.pack(
            "<Iiiiiii",
            magic,
            format_version,
            num_strings,
            orig_table_offset,
            trans_table_offset,
            hash_table_size,
            hash_table_offset,
        )
    )

    # Write original table
    for length, offset in orig_entries:
        output.extend(struct.pack("<ii", length, offset))

    # Write translation table
    for length, offset in trans_entries:
        output.extend(struct.pack("<ii", length, offset))

    # Write actual strings
    output.extend(all_orig_data)
    for b_str in trans_bytes:
        output.extend(b_str)

    mo_path.write_bytes(output)
    print(f"[MO] Compiled: {mo_path} ({num_strings} translations, {len(output)} bytes)")


def main():
    po_dir = PROJECT_ROOT / "po"
    locale_dir = PROJECT_ROOT / "usr" / "share" / "locale"

    # 1. Generate vitre.pot
    generate_pot_file(po_dir / "vitre.pot")

    # 2. Generate and compile each language
    for lang in CATALOG.keys():
        po_file = po_dir / f"{lang}.po"
        generate_po_file(lang, po_file)

        # Compile to standard Debian path
        mo_sys = locale_dir / lang / "LC_MESSAGES" / "vitre.mo"
        compile_po_to_mo(po_file, mo_sys)

        # Also compile flat to po/ for local development
        mo_local = po_dir / f"{lang}.mo"
        compile_po_to_mo(po_file, mo_local)

    print("\n[SUCCESS] All locale files compiled successfully.")


if __name__ == "__main__":
    main()

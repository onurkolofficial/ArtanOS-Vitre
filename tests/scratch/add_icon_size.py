# -*- coding: utf-8 -*-
import sys
sys.stdout.reconfigure(encoding="utf-8")
import os
import re
from pathlib import Path

icon_size_translations = {
    'ar': 'حجم الأيقونات',
    'az': 'Nişan ölçüsü',
    'bs': 'Veličina ikona',
    'cs': 'Velikost ikon',
    'de': 'Symbolgröße',
    'en': 'Icon Size',
    'es': 'Tamaño de iconos',
    'fa': 'اندازه آیکون‌ها',
    'fr': 'Taille des icônes',
    'hi': 'आइकन का आकार',
    'hr': 'Veličina ikona',
    'id': 'Ukuran Ikon',
    'ja': 'アイコンのサイズ',
    'ko': '아이콘 크기',
    'ky': 'Сүрөтчөлөрдүн өлчөмү',
    'nl': 'Pictogramgrootte',
    'no': 'Ikonstørrelse',
    'pl': 'Rozmiar ikon',
    'pt': 'Tamanho dos ícones',
    'ro': 'Dimensiunea pictogramelor',
    'ru': 'Размер значков',
    'sk': 'Veľkosť ikon',
    'sl': 'Velikost ikon',
    'sq': 'Madhësia e ikonave',
    'sr': 'Величина икона',
    'sv': 'Ikonstorlek',
    'th': 'ขนาดไอคอน',
    'tr': 'Simge Boyutu',
    'uz': "Nishonlar o'lchami",
    'zh': '图标大小',
}

langs_dir = Path(r"c:\Onur\_ArtanOS_Vitre\src\vitre_locales\languages")

for lang, translation in icon_size_translations.items():
    file_path = langs_dir / f"{lang}.py"
    if not file_path.exists():
        print(f"Skipping {file_path}, does not exist")
        continue

    content = file_path.read_text(encoding="utf-8")
    key = "'Icon Size'"
    if key in content:
        print(f"{lang} already has 'Icon Size'")
        continue

    # Insert into CATALOG dictionary alphabetically or before the closing brace
    # Escape quotes if needed
    val_escaped = translation.replace("'", "\\'")
    entry = f"    'Icon Size': '{val_escaped}',\n"

    # Find where 'Icon Theme:' or similar 'Icon' is, or insert before 'Icons:' or 'Idle'
    match = re.search(r"(\s+'Icons':)", content)
    if not match:
        match = re.search(r"(\s+'Icon Theme':)", content)
    if not match:
        match = re.search(r"(\s+'Idle':)", content)
    
    if match:
        idx = match.start()
        new_content = content[:idx] + "\n" + entry.rstrip() + content[idx:]
    else:
        # insert before closing bracket
        last_brace = content.rfind("}")
        if last_brace != -1:
            new_content = content[:last_brace] + entry + content[last_brace:]
        else:
            new_content = content

    file_path.write_text(new_content, encoding="utf-8")
    print(f"Updated {lang} with 'Icon Size': '{translation}'")

print("Finished updating language catalogs.")

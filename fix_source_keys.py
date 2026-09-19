import re
import os

# Mapping of old Turkish keys to new English keys (only the ones used in source code)
SOURCE_KEY_MAP = {
    'Resimler': 'Pictures',
    'Videolar': 'Videos',
    'Ekran Görüntüsü': 'Screenshot',
    'Ekran Görüntüsü Al': 'Take Screenshot',
    'Ekran Kaydı': 'Screen Recording',
    'Yakalama Alanı:': 'Capture Area:',
    'Tam Ekran': 'Full Screen',
    'Yok (Anında)': 'None (Instant)',
    '3 Saniye': '3 seconds',
    '5 Saniye': '5 seconds',
    'Kayıt Alanı:': 'Recording Area:',
    'Üst Kontrol Çubuğu ile Başlat (HUD Bar)': 'Start with Top Control Bar (HUD Bar)',
    'Kare Hızı (FPS):': 'Frame Rate (FPS):',
    '30 FPS (Standart)': '30 FPS (Standard)',
    '60 FPS (Yüksek Kalite)': '60 FPS (High Quality)',
    'Kaydı Başlat': 'Start Recording',
    'Son Kayıtlar': 'Recent Recordings',
    'Kayıt Ayarları': 'Recording Settings',
    'Mikrofon / Ses Kaydı Ekle': 'Add Microphone / Audio Recording',
    'Fotoğraflar': 'Photos',
    'Bölge Seçimi': 'Select Area',
    'Duraklat': 'Pause',
    'Durdur & Kaydet': 'Stop & Save',
    'Devam Et': 'Resume',
    'Video Hızı (FPS):': 'Video Speed (FPS):',
    'Video Kaydı': 'Video Recording',
    'Tüm Ekran': 'Full Screen',
}

# Find all Python source files (excluding language files)
src_dir = r'src'

source_files = []
for root, dirs, files in os.walk(src_dir):
    if 'vitre_locales' in root:
        continue
    for f in files:
        if f.endswith('.py'):
            source_files.append(os.path.join(root, f))

total_changes = 0
for fpath in sorted(source_files):
    with open(fpath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    original = content
    changes = []
    
    for old_key, new_key in SOURCE_KEY_MAP.items():
        # Escape for regex
        old_escaped = re.escape(old_key)
        
        # Match _("old_key") or _('old_key')
        pattern = r'_\(["\']' + old_escaped + r'["\']'
        
        matches = list(re.finditer(pattern, content))
        if matches:
            for m in reversed(matches):
                quote_char = content[m.start() + 2]
                replacement = f'_{quote_char}{new_key}{quote_char}'
                content = content[:m.start()] + replacement + content[m.end():]
            changes.append(f'  _("{old_key}") -> _("{new_key}") ({len(matches)}x)')
    
    if content != original:
        with open(fpath, 'w', encoding='utf-8') as f:
            f.write(content)
        rel = os.path.relpath(fpath, src_dir)
        print(f"FIXED {rel} ({len(changes)} changes)")
        for c in changes:
            print(c)
        total_changes += len(changes)

print(f"\nTotal source code changes: {total_changes}")

import re
import os

# Fix broken _"text") patterns -> _("text")
# The fix_source_keys.py incorrectly replaced _("text") with _"text")

src_dir = r'src'
total_fixes = 0

for root, dirs, files in os.walk(src_dir):
    for f in files:
        if f.endswith('.py'):
            fpath = os.path.join(root, f)
            with open(fpath, 'r', encoding='utf-8') as fh:
                content = fh.read()
            
            original = content
            
            # Fix pattern: _"text" -> _("text")  (missing opening paren)
            content = re.sub(r'(?<!\()"([^"]+?)"\)', r'("\1")', content)
            content = re.sub(r"(?<!\()'([^']+?)'\)", r"('\1')", content)
            
            if content != original:
                with open(fpath, 'w', encoding='utf-8') as fh:
                    fh.write(content)
                rel = os.path.relpath(fpath, src_dir)
                print(f"FIXED {rel}")
                total_fixes += 1

print(f"\nTotal files fixed: {total_fixes}")

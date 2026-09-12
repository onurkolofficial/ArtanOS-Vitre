import subprocess
import time
import sys

print("Starting vitre_shell main.py in test subprocess...")
proc = subprocess.Popen([sys.executable, "src/vitre_shell/main.py"])
time.sleep(3)

print("Checking if process is running:", proc.poll() is None)
if proc.poll() is None:
    print("Sending terminate / kill to test clean shutdown...")
    proc.terminate()
    try:
        proc.wait(timeout=5)
        print("Process exited cleanly with code:", proc.returncode)
    except subprocess.TimeoutExpired:
        print("Process timed out after terminate!")
        proc.kill()
        sys.exit(1)

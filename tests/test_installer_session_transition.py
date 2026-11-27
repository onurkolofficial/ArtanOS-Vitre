# -*- coding: utf-8 -*-
"""
Regression tests for the live desktop -> Install Mode session transition.

The transition is a detached ``/bin/sh -c`` script. Because ``pkill -f``
matches a process's full command line, a plain ``vitre_shell/main.py`` pattern
also matched the transition shell itself, killing it before it could launch the
installer. The observable symptom was a desktop that went black, then stayed
black, when "Install ArtanOS" was started from the desktop shortcut.
"""

import re
import unittest
from pathlib import PurePosixPath

from src.vitre_installer.core.engine import InstallerBackend


# PurePosixPath keeps the Linux path intact when the test suite runs on Windows.
AUTOSTART = PurePosixPath("/usr/lib/artan/config/wayland/autostart")


class TestInstallModeTransition(unittest.TestCase):
    def test_transition_script_does_not_match_its_own_pkill_pattern(self):
        script = InstallerBackend._build_install_mode_transition_script(AUTOSTART)

        # pkill -f sees the whole transition script as its own command line.
        # The pattern must not match that script, or the transition kills
        # itself before launching the installer.
        self.assertNotIn("vitre_shell/main.py", script)
        self.assertIsNone(re.search(r"[v]itre_shell/main.py", script))

    def test_transition_pattern_still_matches_the_running_shell(self):
        shell_cmdline = "python3 /usr/lib/artan/src/vitre_shell/main.py"

        self.assertIsNotNone(re.search(r"[v]itre_shell/main.py", shell_cmdline))

    def test_transition_launches_autostart_in_install_mode(self):
        script = InstallerBackend._build_install_mode_transition_script(AUTOSTART)

        self.assertIn('ARTAN_MODE=install /bin/sh "/usr/lib/artan/config/wayland/autostart"', script)

    def test_transition_falls_back_to_installer_wrapper(self):
        script = InstallerBackend._build_install_mode_transition_script(None)

        self.assertIn("ARTAN_MODE=install vitre-installer --install-session", script)


if __name__ == "__main__":
    unittest.main()

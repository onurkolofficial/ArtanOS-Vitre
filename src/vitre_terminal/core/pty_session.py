# -*- coding: utf-8 -*-
"""
Vitre Terminal - Core Subsystem: PTY & Subprocess Session Engine
Handles real-time bidirectional communication with bash/zsh/sh/powershell processes.
"""

import os
import sys
import struct
import signal
import threading
from typing import Optional
from pathlib import Path

from PySide6.QtCore import QObject, Signal, QProcess


class PtySession(QObject):
    """
    Manages an interactive pseudo-terminal session.
    Emits data_ready(bytes) when process outputs characters.
    Emits process_finished(int) when process exits.
    """
    data_ready = Signal(bytes)
    process_finished = Signal(int)
    title_changed = Signal(str)

    def __init__(self, command: str = "", working_dir: str = "", env: dict = None, parent=None):
        super().__init__(parent)
        self.command = command
        self.working_dir = working_dir or str(Path.home())
        self.custom_env = env or {}
        self.is_running = False
        self.pid: Optional[int] = None
        self.master_fd: Optional[int] = None
        self.cols = 80
        self.rows = 24
        self._reader_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._qprocess: Optional[QProcess] = None

    def start(self, cols: int = 80, rows: int = 24):
        """Starts the interactive shell session."""
        self.cols = max(10, cols)
        self.rows = max(4, rows)
        
        if os.name != "nt":
            self._start_unix_pty()
        else:
            self._start_windows_process()

    def _start_unix_pty(self):
        """Spawns interactive shell inside POSIX pseudo-terminal (PTY)."""
        try:
            import pty
            import fcntl
            import termios

            # Prepare working directory
            cwd = self.working_dir
            if not os.path.isdir(cwd):
                cwd = str(Path.home())

            # Prepare shell command
            shell_cmd = self.command
            if not shell_cmd:
                shell_cmd = os.environ.get("SHELL", "/bin/bash")
                if not os.path.exists(shell_cmd):
                    shell_cmd = "/bin/sh"

            # Create PTY pair
            master_fd, slave_fd = os.openpty()
            self.master_fd = master_fd

            # Set initial winsize
            winsize = struct.pack("HHHH", self.rows, self.cols, 0, 0)
            fcntl.ioctl(master_fd, termios.TIOCSWINSZ, winsize)

            # Fork process
            pid = os.fork()
            if pid == 0:
                # CHILD PROCESS
                os.close(master_fd)
                os.setsid()
                
                # Make slave the controlling terminal
                fcntl.ioctl(slave_fd, termios.TIOCSCTTY, 0)
                
                # Redirect standard I/O to slave PTY
                os.dup2(slave_fd, 0)
                os.dup2(slave_fd, 1)
                os.dup2(slave_fd, 2)
                if slave_fd > 2:
                    os.close(slave_fd)

                # Set environment
                env = os.environ.copy()
                env["TERM"] = "xterm-256color"
                env["COLORTERM"] = "truecolor"
                env["VITRE_TERMINAL"] = "1.0.0"
                env["PWD"] = cwd
                env.update(self.custom_env)

                try:
                    os.chdir(cwd)
                except Exception:
                    pass

                # Execute shell
                is_admin = False
                try:
                    from src.vitre_shell.services.auth_service import is_running_as_admin
                    is_admin = is_running_as_admin()
                except Exception:
                    is_admin = (os.environ.get("VITRE_ADMIN") == "1" or os.environ.get("ARTAN_ADMIN") == "1")

                if is_admin and os.geteuid() != 0:
                    import shutil
                    sudo_path = shutil.which("sudo") or "/usr/bin/sudo"
                    if os.path.exists(sudo_path):
                        shell_cmd = sudo_path
                        shell_args = [sudo_path, "-s"]
                    else:
                        shell_args = [shell_cmd]
                        if "bash" in shell_cmd or "zsh" in shell_cmd:
                            shell_args.append("-i")
                else:
                    shell_args = [shell_cmd]
                    if "bash" in shell_cmd or "zsh" in shell_cmd:
                        shell_args.append("-i")

                os.execvpe(shell_cmd, shell_args, env)
                os._exit(1)

            else:
                # PARENT PROCESS
                os.close(slave_fd)
                self.pid = pid
                self.is_running = True
                
                # Set non-blocking read or spawn threaded reader
                self._stop_event.clear()
                self._reader_thread = threading.Thread(
                    target=self._unix_read_loop,
                    args=(master_fd,),
                    daemon=True,
                    name=f"PTYReader-{pid}"
                )
                self._reader_thread.start()

        except Exception as err:
            self.is_running = False
            msg = f"\r\n[Vitre Terminal] Başlatma Hatası: {err}\r\n".encode("utf-8")
            self.data_ready.emit(msg)
            self.process_finished.emit(1)

    def _unix_read_loop(self, fd: int):
        """Reads output bytes from Unix PTY master fd."""
        try:
            while not self._stop_event.is_set():
                try:
                    data = os.read(fd, 4096)
                    if not data:
                        break
                    self.data_ready.emit(data)
                except (OSError, IOError):
                    break
        finally:
            self.is_running = False
            try:
                os.close(fd)
            except Exception:
                pass
            
            exit_code = 0
            if self.pid:
                try:
                    _, status = os.waitpid(self.pid, os.WNOHANG)
                    if os.WIFEXITED(status):
                        exit_code = os.WEXITSTATUS(status)
                except Exception:
                    pass
            self.process_finished.emit(exit_code)

    def _start_windows_process(self):
        """Spawns interactive shell via QProcess on Windows."""
        try:
            self._qprocess = QProcess(self)
            self._qprocess.setWorkingDirectory(self.working_dir)

            # Setup environment
            env_vars = QProcess.systemEnvironment()
            env_vars.append("TERM=xterm-256color")
            env_vars.append("COLORTERM=truecolor")
            env_vars.append("VITRE_TERMINAL=1.0.0")
            self._qprocess.setEnvironment(env_vars)

            self._qprocess.readyReadStandardOutput.connect(self._on_win_stdout)
            self._qprocess.readyReadStandardError.connect(self._on_win_stderr)
            self._qprocess.finished.connect(self._on_win_finished)

            shell_cmd = self.command
            args = []
            if not shell_cmd:
                shell_cmd = "powershell.exe"
                args = ["-NoLogo", "-NoExit"]
            elif "powershell" in shell_cmd.lower():
                args = ["-NoLogo"]

            self._qprocess.start(shell_cmd, args)
            self.is_running = True
            self.pid = int(self._qprocess.processId())

            welcome = (
                b"\x1b[1;36m=== Vitre Terminal (Geli\xc5\x9ftirme Modu) ===\x1b[0m\r\n"
                b"\x1b[90mKabuk:\x1b[0m " + shell_cmd.encode("utf-8") + b"\r\n\r\n"
            )
            self.data_ready.emit(welcome)

        except Exception as err:
            self.is_running = False
            msg = f"\r\n[Vitre Terminal] Başlatma Hatası: {err}\r\n".encode("utf-8")
            self.data_ready.emit(msg)
            self.process_finished.emit(1)

    def _on_win_stdout(self):
        if self._qprocess:
            data = self._qprocess.readAllStandardOutput().data()
            if data:
                self.data_ready.emit(bytes(data))

    def _on_win_stderr(self):
        if self._qprocess:
            data = self._qprocess.readAllStandardError().data()
            if data:
                self.data_ready.emit(bytes(data))

    def _on_win_finished(self, exit_code: int, exit_status):
        self.is_running = False
        self.process_finished.emit(exit_code)

    def write(self, data: bytes):
        """Writes input bytes to the running shell session."""
        if not self.is_running:
            return

        if os.name != "nt" and self.master_fd is not None:
            try:
                os.write(self.master_fd, data)
            except Exception:
                pass
        elif self._qprocess and self._qprocess.state() == QProcess.ProcessState.Running:
            try:
                self._qprocess.write(data)
            except Exception:
                pass

    def resize(self, cols: int, rows: int):
        """Updates PTY terminal dimensions (rows & cols)."""
        self.cols = max(10, cols)
        self.rows = max(4, rows)
        if os.name != "nt" and self.master_fd is not None and self.is_running:
            try:
                import fcntl
                import termios
                winsize = struct.pack("HHHH", self.rows, self.cols, 0, 0)
                fcntl.ioctl(self.master_fd, termios.TIOCSWINSZ, winsize)
            except Exception:
                pass

    def send_signal(self, sig: int):
        """Sends a POSIX signal to the child process."""
        if self.pid and self.is_running:
            try:
                if os.name != "nt":
                    os.kill(self.pid, sig)
                else:
                    if self._qprocess:
                        self._qprocess.terminate()
            except Exception:
                pass

    def terminate(self):
        """Terminates the shell session."""
        self._stop_event.set()
        if os.name != "nt":
            if self.pid and self.is_running:
                try:
                    os.kill(self.pid, signal.SIGTERM)
                except Exception:
                    pass
            if self.master_fd is not None:
                try:
                    os.close(self.master_fd)
                except Exception:
                    pass
                self.master_fd = None
        else:
            if self._qprocess:
                self._qprocess.kill()
        self.is_running = False


__all__ = ["PtySession"]

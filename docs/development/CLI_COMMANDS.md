# CLI Parameters & Command Integration Guide

This guide explains how to define, parse, and handle **Command-Line Interface (CLI)** arguments in native Artan Linux applications using the `VitreApplication` framework.

---

## 1. Overview & Built-In CLI Arguments

Every application inheriting from `VitreApplication` automatically receives standardized command-line arguments without writing any boilerplate code.

```bash
python src/my_app/main.py --help
```

### Automatically Handled Arguments:
| Argument | Description | Example |
| :--- | :--- | :--- |
| `-h`, `--help` | Displays application description, version, and available flags | `vitre-app --help` |
| `-v`, `--version` | Outputs application version string and exits | `vitre-app --version` |
| `--theme {dark,light,system}` | Forces specific color theme for this session | `vitre-app --theme light` |
| `--locale LOCALE` | Overrides language translation code | `vitre-app --locale tr` |
| `--debug` | Enables verbose debug logging | `vitre-app --debug` |
| `files ...` | Captures positional file paths passed to the app | `vitre-notepad doc.txt` |

---

## 2. Adding Custom CLI Parameters

To add custom application flags or options, override the `_create_arg_parser()` method in your `VitreApplication` subclass:

```python
import argparse
from src.vitre_ui import VitreApplication

class MyCustomApp(VitreApplication):
    def _create_arg_parser(self) -> argparse.ArgumentParser:
        # 1. Inherit built-in flags (--help, --version, --theme, etc.)
        parser = super()._create_arg_parser()

        # 2. Add custom choices/options
        parser.add_argument(
            "--mode",
            choices=["normal", "advanced", "compact"],
            default=None,
            help="Select initial UI mode"
        )

        # 3. Add boolean flags
        parser.add_argument(
            "--read-only",
            action="store_true",
            help="Open editor in read-only mode"
        )

        # 4. Add custom value options
        parser.add_argument(
            "--port",
            type=int,
            default=8080,
            help="Custom listener port"
        )

        return parser
```

### Accessing Parsed Arguments in Lifecycle Hooks:
Parsed arguments are stored in `self._parsed_args`:

```python
def on_start(self):
    if self._parsed_args:
        if self._parsed_args.read_only:
            self.main_window.set_read_only(True)
        if self._parsed_args.mode:
            self.main_window.set_view_mode(self._parsed_args.mode)
```

---

## 3. Headless / Terminal-Only Command Mode (No GUI)

Sometimes an application should perform a task directly in the terminal without opening a graphical window (for example, `vitre-calculator --c "(2x10)/4"` to calculate directly, or `vitre-files --info <path>`).

Override the `run()` method to intercept CLI flags before window initialization:

```python
import sys
from typing import Optional, List

class MyQuickApp(VitreApplication):
    def _create_arg_parser(self) -> argparse.ArgumentParser:
        parser = super()._create_arg_parser()
        parser.add_argument(
            "-c", "--calc", "--c",
            dest="cli_calc",
            nargs="*",
            help="Direct calculation expression (e.g. --c '(2x10)/4')"
        )
        return parser

    def run(self, argv: Optional[List[str]] = None) -> int:
        args = self.parse_arguments(argv)

        # Check if headless CLI mode was triggered
        if args and args.cli_calc is not None:
            expression = " ".join(args.cli_calc).strip()
            try:
                # Perform computation directly without launching Qt GUI
                result = evaluate_math(expression)
                print(result)
                return 0  # Clean terminal exit code
            except Exception as e:
                print(f"Error: {e}", file=sys.stderr)
                return 1

        # Fallback: Launch normal acrylic desktop GUI
        return super().run(argv)
```

---

## 4. Handling CLI Arguments in Single-Instance Mode

When `single_instance=True` (default), secondary launches of the application intercept CLI arguments and forward them over local IPC (`SingleInstanceGuard`) to the primary instance.

Implement `on_new_instance(args, cwd)` to process incoming commands in the live window:

```python
def on_new_instance(self, args: List[str], cwd: str) -> None:
    # 1. Bring existing window to the foreground
    super().on_new_instance(args, cwd)

    # 2. Parse incoming flags
    for i, arg in enumerate(args):
        if arg == "--mode" and i + 1 < len(args):
            mode = args[i + 1]
            self.main_window.set_mode(mode)
        elif arg == "--reload":
            self.main_window.reload_content()
```

---

## 5. File Association Arguments

When a user double-clicks an associated file in the file manager, or runs `vitre-app /path/to/file.ext`:
- Initial launch routes to `on_open_file(file_path)` during startup.
- Secondary launch routes through `on_new_instance()` and invokes `on_open_file()`.

```python
def on_open_file(self, file_path: str) -> None:
    print(f"Opening file: {file_path}")
    self.main_window.tab_widget.open_file_tab(file_path)
```

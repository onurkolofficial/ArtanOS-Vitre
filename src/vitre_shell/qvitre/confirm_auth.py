"""
QVitre Confirm & Auth Dialogs — re-export for shell-wide use.
Provides frosted-glass DeleteConfirmDialog, AdminAuthDialog & AppActionConfirmDialog
"""
from src.vitre_files.dialogs import DeleteConfirmDialog, AdminAuthDialog, AppActionConfirmDialog, OpenWithDialog

__all__ = ["DeleteConfirmDialog", "AdminAuthDialog", "AppActionConfirmDialog", "OpenWithDialog"]


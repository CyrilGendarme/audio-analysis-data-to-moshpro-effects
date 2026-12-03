"""
Error dialog and modal windows for the application.

Provides user-friendly error messages and troubleshooting information.
"""

import logging
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QGridLayout, QLabel, QMessageBox,
                             QPushButton, QWidget)
from qt_ui_kit import font, mono_label, title_label
from qt_ui_kit.theme import FONT_BOLD, SPACE_MD, SPACE_XS

from .qt_support import ensure_app

logger = logging.getLogger(__name__)

# Return values of the retry/cancel dialogs (same strings as Tk's messagebox.RETRY / CANCEL).
RETRY = "retry"
CANCEL = "cancel"


def _ask_retry_cancel(parent: Optional[QWidget], title: str, message: str) -> str:
    """Warning box with Retry / Cancel; returns RETRY or CANCEL."""
    ensure_app()
    box = QMessageBox(QMessageBox.Icon.Warning, title, message,
                      QMessageBox.StandardButton.Retry | QMessageBox.StandardButton.Cancel, parent)
    answer = box.exec()
    return RETRY if answer == QMessageBox.StandardButton.Retry else CANCEL


class ConnectionErrorDialog:
    """Modal dialog for WebSocket/connection errors."""

    ERROR_MESSAGES = {
        1225: {
            "title": "Connection Refused",
            "short": "Remote system refused the connection",
            "details": "The MoshPro API server is not responding on the configured host and port.",
            "suggestions": [
                "1. Ensure MoshPro is running and listening for connections",
                "2. Check the API host: {api_host}",
                "3. Check the API port: {api_port}",
                "4. Verify network connectivity (firewall, VPN, etc.)",
                "5. Check MoshPro logs for errors",
                "6. Try restarting MoshPro",
            ],
        },
        10061: {  # Windows WSAECONNREFUSED
            "title": "Connection Refused (Socket)",
            "short": "Cannot connect to server",
            "details": "The connection to MoshPro API was refused.",
            "suggestions": [
                "1. Verify MoshPro is running",
                "2. Check firewall settings",
                "3. Verify the API address is correct: {api_host}:{api_port}",
                "4. Try connecting directly: telnet {api_host} {api_port}",
            ],
        },
        10060: {  # Windows WSAETIMEDOUT
            "title": "Connection Timeout",
            "short": "Server not responding within timeout period",
            "details": "The connection to MoshPro API timed out.",
            "suggestions": [
                "1. Check if MoshPro is running",
                "2. Verify network connectivity",
                "3. Increase the connection timeout if needed",
                "4. Check if the server is overloaded",
            ],
        },
        111: {  # Linux ECONNREFUSED
            "title": "Connection Refused",
            "short": "Connection refused by server",
            "details": "The MoshPro API server refused the connection.",
            "suggestions": [
                "1. Start the MoshPro API server",
                "2. Verify it's listening on {api_host}:{api_port}",
                "3. Check firewall rules",
            ],
        },
    }

    @staticmethod
    def show_error(
        parent: Optional[QWidget],
        error: Exception,
        api_host: str = "127.0.0.1",
        api_port: int = 8768,
    ):
        """
        Show a connection error dialog with troubleshooting information.

        Args:
            parent: Parent window, or None
            error: The exception that occurred
            api_host: API host address
            api_port: API port number

        Returns:
            RETRY or CANCEL
        """
        # Try to extract error code
        error_code = None
        error_str = str(error)

        # Parse WinError code
        if "WinError" in error_str:
            try:
                error_code = int(error_str.split("WinError")[1].split("]")[0].strip())
            except (ValueError, IndexError):
                pass

        # Get message template
        msg_template = ConnectionErrorDialog.ERROR_MESSAGES.get(
            error_code,
            {
                "title": "Connection Error",
                "short": "Failed to connect to MoshPro API",
                "details": str(error),
                "suggestions": [
                    "1. Check that MoshPro is running",
                    "2. Verify the API address: {api_host}:{api_port}",
                    "3. Check network connectivity",
                    "4. Review the application logs for more details",
                ],
            },
        )

        # Format suggestions with actual values
        formatted_suggestions = []
        for suggestion in msg_template["suggestions"]:
            formatted = suggestion.format(api_host=api_host, api_port=api_port)
            formatted_suggestions.append(formatted)

        # Create detailed message
        detailed_message = f"""{msg_template['details']}

Error Details:
{error_str}

Troubleshooting Steps:
{chr(10).join(formatted_suggestions)}

Would you like to continue waiting or exit the application?"""

        # Show dialog
        return _ask_retry_cancel(parent, msg_template["title"], detailed_message)


class StatusDialog:
    """Modal dialog showing application status and configuration."""

    @staticmethod
    def show_config(
        parent: Optional[QWidget],
        config: dict,
    ):
        """
        Show a configuration status dialog.

        Args:
            parent: Parent window
            config: Configuration dictionary with keys like
                   'effects_config', 'tonality_config', 'api_host', 'api_port', etc.
        """
        ensure_app()
        dialog = QDialog(parent)
        dialog.setWindowTitle("Application Configuration")
        dialog.resize(500, 400)
        dialog.setModal(True)

        grid = QGridLayout(dialog)
        grid.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)
        grid.setHorizontalSpacing(SPACE_MD)
        grid.setVerticalSpacing(SPACE_XS)

        # Title
        grid.addWidget(title_label("MoshPro Audio Analysis Configuration"), 0, 0, 1, 2)
        grid.setRowMinimumHeight(1, SPACE_MD)

        # Configuration items
        row = 2
        for key, value in config.items():
            key_label = QLabel(f"{key}:")
            key_label.setFont(font(FONT_BOLD))
            grid.addWidget(key_label, row, 0)
            grid.addWidget(mono_label(str(value)), row, 1)
            row += 1

        # Close button
        grid.setRowMinimumHeight(row, SPACE_MD)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(dialog.accept)
        grid.addWidget(close_btn, row + 1, 0, 1, 2, Qt.AlignmentFlag.AlignHCenter)
        grid.setRowStretch(row + 2, 1)
        grid.setColumnStretch(1, 1)

        dialog.exec()


def show_error_popup(
    error_type: str,
    error_message: str,
    details: str = "",
    api_host: str = "127.0.0.1",
    api_port: int = 8768,
) -> str:
    """
    Show an error popup with the given information.

    Args:
        error_type: Type of error (e.g., "Connection Error")
        error_message: Main error message
        details: Additional details
        api_host: API host for suggestions
        api_port: API port for suggestions

    Returns:
        "retry" or "cancel"
    """
    full_message = f"{error_message}"
    if details:
        full_message += f"\n\nDetails:\n{details}"
    full_message += f"\n\nAPI Address: {api_host}:{api_port}"

    return _ask_retry_cancel(None, error_type, full_message)

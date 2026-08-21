"""
Error dialog and modal windows for the application.

Provides user-friendly error messages and troubleshooting information.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import logging

logger = logging.getLogger(__name__)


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
        parent: tk.Widget,
        error: Exception,
        api_host: str = "127.0.0.1",
        api_port: int = 8765,
    ):
        """
        Show a connection error dialog with troubleshooting information.

        Args:
            parent: Parent window (tk.Tk or tk.Toplevel)
            error: The exception that occurred
            api_host: API host address
            api_port: API port number
        """
        root = parent if isinstance(parent, tk.Tk) else tk.Tk()
        root.withdraw()  # Hide the root window initially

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
        result = messagebox.showwarning(
            title=msg_template["title"],
            message=detailed_message,
            icon=messagebox.WARNING,
            type=messagebox.RETRYCANCEL,
        )

        root.destroy()
        return result


class StatusDialog:
    """Modal dialog showing application status and configuration."""

    @staticmethod
    def show_config(
        parent: tk.Widget,
        config: dict,
    ):
        """
        Show a configuration status dialog.

        Args:
            parent: Parent window
            config: Configuration dictionary with keys like
                   'effects_config', 'tonality_config', 'api_host', 'api_port', etc.
        """
        root = tk.Tk()
        root.title("Application Configuration")
        root.geometry("500x400")
        root.transient(parent if isinstance(parent, tk.Tk) else None)
        root.grab_set()

        # Main frame
        main_frame = ttk.Frame(root, padding="10")
        main_frame.grid(row=0, column=0, sticky="nsew")

        # Title
        title_label = ttk.Label(
            main_frame,
            text="MoshPro Audio Analysis Configuration",
            font=("Arial", 12, "bold"),
        )
        title_label.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

        # Configuration items
        row = 1
        for key, value in config.items():
            key_label = ttk.Label(main_frame, text=f"{key}:", font=("Arial", 10, "bold"))
            key_label.grid(row=row, column=0, sticky="w", padx=(10, 5))

            value_label = ttk.Label(main_frame, text=str(value), font=("Courier", 10))
            value_label.grid(row=row, column=1, sticky="w", padx=(5, 10))

            row += 1

        # Close button
        close_btn = ttk.Button(main_frame, text="Close", command=root.destroy)
        close_btn.grid(row=row, column=0, columnspan=2, pady=(10, 0))

        root.mainloop()


def show_error_popup(
    error_type: str,
    error_message: str,
    details: str = "",
    api_host: str = "127.0.0.1",
    api_port: int = 8765,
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
    root = tk.Tk()
    root.withdraw()

    full_message = f"{error_message}"
    if details:
        full_message += f"\n\nDetails:\n{details}"
    full_message += f"\n\nAPI Address: {api_host}:{api_port}"

    result = messagebox.showwarning(
        title=error_type,
        message=full_message,
        type=messagebox.RETRYCANCEL,
    )

    root.destroy()

    return "retry" if result == messagebox.RETRY else "cancel"

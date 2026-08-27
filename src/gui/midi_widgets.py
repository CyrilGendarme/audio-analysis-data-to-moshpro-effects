"""
Widget builders for MIDI GUI helper.

Builders for UI components and parameter input widgets.
"""

import tkinter as tk
from tkinter import ttk
from typing import Dict, Callable, Any


class EffectInfoBuilder:
    """Builds UI components for displaying and editing effect information."""
    
    @staticmethod
    def build_info_section(parent: tk.Widget, command_callback: Callable = None) -> Dict[str, Any]:
        """
        Build the effect information display section.
        
        Returns:
            Dictionary with widget references
        """
        widgets = {}
        
        # Info frame
        info_frame = ttk.LabelFrame(parent, text="Effect Information", padding=10)
        info_frame.pack(side=tk.TOP, fill=tk.BOTH, padx=5, pady=5)
        
        ttk.Label(info_frame, text="Name:").pack(anchor=tk.W)
        name_label = ttk.Label(info_frame, text="(No effect selected)", foreground="blue")
        name_label.pack(anchor=tk.W, padx=20)
        widgets['name_label'] = name_label
        
        ttk.Label(info_frame, text="MIDI CC:").pack(anchor=tk.W)
        cc_label = ttk.Label(info_frame, text="")
        cc_label.pack(anchor=tk.W, padx=20)
        widgets['cc_label'] = cc_label
        
        ttk.Label(info_frame, text="Description:").pack(anchor=tk.W, pady=(10, 0))
        desc_text = tk.Text(info_frame, height=4, width=60, wrap=tk.WORD)
        desc_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        widgets['desc_text'] = desc_text
        
        return widgets

    @staticmethod
    def build_value_input_section(parent: tk.Widget) -> Dict[str, Any]:
        """
        Build the value input section for sending MIDI values.
        
        Returns:
            Dictionary with widget references
        """
        widgets = {}
        
        input_frame = ttk.LabelFrame(parent, text="Send MIDI Value", padding=10)
        input_frame.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)
        
        ttk.Label(input_frame, text="Value (0-127):").pack(anchor=tk.W)
        
        slider_frame = ttk.Frame(input_frame)
        slider_frame.pack(fill=tk.X, padx=5, pady=5)
        
        value_var = tk.IntVar(value=0)
        slider = ttk.Scale(slider_frame, from_=0, to=127, orient=tk.HORIZONTAL, 
                          variable=value_var, command=lambda v: update_label(int(float(v))))
        slider.pack(side=tk.LEFT, fill=tk.X, expand=True)
        widgets['value_var'] = value_var
        widgets['slider'] = slider
        
        value_label = ttk.Label(slider_frame, text="0")
        value_label.pack(side=tk.LEFT, padx=5, width=5)
        widgets['value_label'] = value_label
        
        def update_label(val):
            value_label.config(text=str(val))
        
        entry_frame = ttk.Frame(input_frame)
        entry_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(entry_frame, text="Or enter value:").pack(side=tk.LEFT)
        entry = ttk.Entry(entry_frame, width=10)
        entry.pack(side=tk.LEFT, padx=5)
        widgets['value_entry'] = entry
        
        send_btn = ttk.Button(input_frame, text="Send MIDI CC")
        send_btn.pack(pady=10)
        widgets['send_btn'] = send_btn
        
        return widgets

    @staticmethod
    def build_note_input_section(parent: tk.Widget) -> Dict[str, Any]:
        """
        Build the note input section for MIDI note messages.
        
        Returns:
            Dictionary with widget references
        """
        widgets = {}
        
        note_frame = ttk.LabelFrame(parent, text="Send MIDI Note", padding=10)
        note_frame.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)
        
        ttk.Label(note_frame, text="Note Number (0-127):").pack(anchor=tk.W)
        note_var = tk.IntVar(value=60)
        ttk.Spinbox(note_frame, from_=0, to=127, textvariable=note_var, width=10).pack(anchor=tk.W, padx=5, pady=5)
        widgets['note_var'] = note_var
        
        ttk.Label(note_frame, text="Velocity (0-127):").pack(anchor=tk.W)
        velocity_var = tk.IntVar(value=100)
        ttk.Spinbox(note_frame, from_=0, to=127, textvariable=velocity_var, width=10).pack(anchor=tk.W, padx=5, pady=5)
        widgets['velocity_var'] = velocity_var
        
        send_note_btn = ttk.Button(note_frame, text="Send Note")
        send_note_btn.pack(pady=5)
        widgets['send_note_btn'] = send_note_btn
        
        return widgets

    @staticmethod
    def build_status_section(parent: tk.Widget) -> Dict[str, Any]:
        """
        Build the status display section.
        
        Returns:
            Dictionary with widget references
        """
        widgets = {}
        
        status_frame = ttk.LabelFrame(parent, text="Status", padding=10)
        status_frame.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)
        
        status_text = tk.Text(status_frame, height=5, width=60)
        status_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        widgets['status_text'] = status_text
        
        clear_btn = ttk.Button(status_frame, text="Clear Status")
        clear_btn.pack(pady=5)
        widgets['clear_btn'] = clear_btn
        
        return widgets

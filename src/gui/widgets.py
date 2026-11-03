"""
GUI widget builders for effects configuration.

Contains methods for building UI tabs and widget layouts.
"""

import logging
import tkinter as tk
from tkinter import ttk
from typing import Dict, Optional

from ..config import MoshProPresetExporter
from ..types import MoshProEffect

logger = logging.getLogger(__name__)


# Audio features metadata
AUDIO_FEATURES = {
    "EventFeatures": {
        "onset_detected": "bool - Percussive attack detected",
        "beat_detected": "bool - Musical beat detected",
    },
    "FastFeatures": {
        "onset_strength": "float 0-1 - Attack intensity",
        "percussive_peak_strength": "float 0-1 - Peak intensity",
        "raw_energy": "float 0-1 - Raw audio energy",
        "is_percussive_peak": "bool - Peak detected",
        "beat_phase": "float 0-1 - 0 at a beat, rising to 1 before the next",
        "beat_confidence": "float 0-1 - Beat tracker lock quality",
        "tempo_bpm": "float - Tempo the beat tracker uses",
    },
    "MediumFeatures": {
        "bass_energy": "float 0-1 - Low freq energy (20-250Hz)",
        "mid_energy": "float 0-1 - Mid freq energy (250-4000Hz)",
        "high_energy": "float 0-1 - High freq energy (4000-20000Hz)",
        "bass_energy_delta": "float - Change in bass energy",
        "overall_energy_delta": "float - Change in overall energy",
        "custom_energy": "float 0-1 - Custom band set in the analysis GUI",
    },
    "SlowFeatures": {
        "overall_amplitude": "float - Overall volume",
        "rms": "float 0-1 - RMS energy in window",
        "peak": "float 0-1 - Peak volume in window",
        "key_confidence": "float 0-1 - Key detection confidence",
        "beat_confidence": "float 0-1 - Average beat confidence",
        "beat_stability": "float 0-1 - Tempo consistency",
        "bass_energy": "float 0-1 - Low freq energy",
        "mid_energy": "float 0-1 - Mid freq energy",
        "high_energy": "float 0-1 - High freq energy",
        "spectral_density_low": "float - Low spectral density",
        "spectral_density_mid": "float - Mid spectral density",
        "spectral_density_high": "float - High spectral density",
        "estimated_bpm": "float - Estimated BPM",
        "average_energy": "float - Average energy level",
        "energy_variance": "float - Energy variation",
        "energy_trend": "float - Energy direction",
    },
}


class MappingsTabBuilder:
    """Builds the continuous mappings configuration tab."""
    
    @staticmethod
    def build_tab(parent_frame: ttk.Frame, moshpro_effects: Dict[str, MoshProEffect]) -> Dict:
        """
        Build the mappings tab UI.
        
        Returns dict with references to UI widgets.
        """
        widgets = {}
        
        # Left panel: Available features
        left_frame = ttk.LabelFrame(parent_frame, text="Audio Features", padding=10)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(left_frame, text="Select feature to map:").pack()
        
        features_tree = ttk.Treeview(left_frame, height=20)
        features_tree.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        widgets['features_tree'] = features_tree
        
        # Populate feature tree
        for tier, features in AUDIO_FEATURES.items():
            tier_id = features_tree.insert("", tk.END, text=tier, open=True)
            for feature_name, feature_desc in features.items():
                if tier != "EventFeatures":  # Skip event features in mappings
                    full_name = f"{tier.lower().split('features')[0]}.{feature_name}"
                    features_tree.insert(tier_id, tk.END, text=f"{feature_name}\n  {feature_desc}", 
                                        values=(full_name,))
        
        # Middle panel: Effect mapping configuration
        middle_frame = ttk.LabelFrame(parent_frame, text="Configure Mapping", padding=10)
        middle_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(middle_frame, text="Selected Feature:").pack()
        selected_feature_label = ttk.Label(middle_frame, text="(None)", foreground="blue")
        selected_feature_label.pack()
        widgets['selected_feature_label'] = selected_feature_label
        
        ttk.Separator(middle_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)
        
        # Audio value range
        ttk.Label(middle_frame, text="Audio Value Range:").pack()
        range_frame = ttk.Frame(middle_frame)
        range_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(range_frame, text="Min:").pack(side=tk.LEFT)
        mapping_min_val = tk.DoubleVar(value=0.0)
        ttk.Entry(range_frame, textvariable=mapping_min_val, width=10).pack(side=tk.LEFT, padx=5)
        widgets['mapping_min_val'] = mapping_min_val
        
        ttk.Label(range_frame, text="Max:").pack(side=tk.LEFT)
        mapping_max_val = tk.DoubleVar(value=1.0)
        ttk.Entry(range_frame, textvariable=mapping_max_val, width=10).pack(side=tk.LEFT, padx=5)
        widgets['mapping_max_val'] = mapping_max_val
        
        # Threshold
        ttk.Label(middle_frame, text="Threshold (optional):").pack()
        mapping_threshold = tk.DoubleVar()
        ttk.Entry(middle_frame, textvariable=mapping_threshold, width=10).pack(padx=5, pady=5)
        widgets['mapping_threshold'] = mapping_threshold
        
        # Randomness
        ttk.Label(middle_frame, text="Randomness (0-1):").pack()
        mapping_randomness = tk.DoubleVar(value=0.0)
        ttk.Entry(middle_frame, textvariable=mapping_randomness, width=10).pack(padx=5, pady=5)
        widgets['mapping_randomness'] = mapping_randomness
        
        # Effects selection
        ttk.Separator(middle_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)
        ttk.Label(middle_frame, text="Associated Effects:").pack()
        
        mapping_effects_tree = ttk.Treeview(middle_frame, height=8)
        mapping_effects_tree.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        widgets['mapping_effects_tree'] = mapping_effects_tree
        
        effects_btn_frame = ttk.Frame(middle_frame)
        effects_btn_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Button(effects_btn_frame, text="Add Effect").pack(side=tk.LEFT, padx=2)
        ttk.Button(effects_btn_frame, text="Remove Effect").pack(side=tk.LEFT, padx=2)
        
        # Save mapping
        ttk.Button(middle_frame, text="Save Mapping").pack(pady=10)
        
        # Right panel: Existing mappings
        right_frame = ttk.LabelFrame(parent_frame, text="Saved Mappings", padding=10)
        right_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        mappings_list = tk.Listbox(right_frame, height=20)
        mappings_list.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        widgets['mappings_list'] = mappings_list
        
        btn_frame = ttk.Frame(right_frame)
        btn_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Button(btn_frame, text="Remove Mapping").pack(side=tk.LEFT, padx=2)
        
        return widgets


class EnvelopesTabBuilder:
    """Builds the event envelopes configuration tab."""
    
    @staticmethod
    def build_tab(parent_frame: ttk.Frame, moshpro_effects: Dict[str, MoshProEffect]) -> Dict:
        """
        Build the envelopes tab UI.
        
        Returns dict with references to UI widgets.
        """
        widgets = {}
        
        # Left panel: Event types
        left_frame = ttk.LabelFrame(parent_frame, text="Event Types", padding=10)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(left_frame, text="Available Events:").pack()
        
        events_tree = ttk.Treeview(left_frame, height=10)
        events_tree.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        events_id = events_tree.insert("", tk.END, text="Events", open=True)
        events_tree.insert(events_id, tk.END, text="onset - Percussive attack", values=("onset",))
        events_tree.insert(events_id, tk.END, text="beat - Musical beat", values=("beat",))
        
        widgets['events_tree'] = events_tree
        
        # Middle panel: Envelope configuration
        middle_frame = ttk.LabelFrame(parent_frame, text="Configure Envelope", padding=10)
        middle_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(middle_frame, text="Selected Event:").pack()
        selected_event_label = ttk.Label(middle_frame, text="(None)", foreground="blue")
        selected_event_label.pack()
        widgets['selected_event_label'] = selected_event_label
        
        ttk.Separator(middle_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)
        
        # Effect selection
        ttk.Label(middle_frame, text="Effect:").pack()
        envelope_effect_var = tk.StringVar()
        envelope_effect_combo = ttk.Combobox(middle_frame, textvariable=envelope_effect_var, width=40)
        envelope_effect_combo['values'] = list(moshpro_effects.keys())
        envelope_effect_combo.pack(padx=5, pady=5, fill=tk.X)
        widgets['envelope_effect_var'] = envelope_effect_var
        widgets['envelope_effect_combo'] = envelope_effect_combo
        
        # MIDI value range
        ttk.Label(middle_frame, text="MIDI Value Range:").pack()
        range_frame = ttk.Frame(middle_frame)
        range_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(range_frame, text="Min:").pack(side=tk.LEFT)
        envelope_min_val = tk.IntVar(value=0)
        ttk.Spinbox(range_frame, from_=0, to=127, textvariable=envelope_min_val, width=10).pack(side=tk.LEFT, padx=5)
        widgets['envelope_min_val'] = envelope_min_val
        
        ttk.Label(range_frame, text="Max:").pack(side=tk.LEFT)
        envelope_max_val = tk.IntVar(value=127)
        ttk.Spinbox(range_frame, from_=0, to=127, textvariable=envelope_max_val, width=10).pack(side=tk.LEFT, padx=5)
        widgets['envelope_max_val'] = envelope_max_val
        
        # Duration
        ttk.Label(middle_frame, text="Duration (ms):").pack()
        envelope_duration = tk.DoubleVar(value=100.0)
        ttk.Entry(middle_frame, textvariable=envelope_duration, width=10).pack(padx=5, pady=5)
        widgets['envelope_duration'] = envelope_duration
        
        # Save envelope
        ttk.Button(middle_frame, text="Save Envelope").pack(pady=10)
        
        # Right panel: Existing envelopes
        right_frame = ttk.LabelFrame(parent_frame, text="Saved Envelopes", padding=10)
        right_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        envelopes_list = tk.Listbox(right_frame, height=20)
        envelopes_list.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        widgets['envelopes_list'] = envelopes_list
        
        btn_frame = ttk.Frame(right_frame)
        btn_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Button(btn_frame, text="Remove Envelope").pack(side=tk.LEFT, padx=2)
        
        return widgets


class ExportTabBuilder:
    """Builds the export to MoshPro tab."""
    
    @staticmethod
    def build_tab(parent_frame: ttk.Frame) -> Dict:
        """
        Build the export tab UI.
        
        Returns dict with references to UI widgets.
        """
        widgets = {}
        
        # Top info frame
        info_frame = ttk.LabelFrame(parent_frame, text="Export Information", padding=10)
        info_frame.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)
        
        info_text = (
            "Export your visual effects configuration to a MoshPro preset file (.pmpreset).\n"
            "The file will be saved to: C:\\Users\\[User]\\AppData\\Roaming\\Mosh-Pro\\Presets\\Special Configs\\\n"
            "Select which effects to include in your preset:"
        )
        ttk.Label(info_frame, text=info_text, justify=tk.LEFT).pack()
        
        # Check MoshPro directory
        if not MoshProPresetExporter.verify_export_path():
            warning_text = "⚠️ Warning: MoshPro presets directory not found. Make sure MoshPro is installed."
            ttk.Label(info_frame, text=warning_text, foreground="red").pack()
        
        # Effects selection frame
        selection_frame = ttk.LabelFrame(parent_frame, text="Select Effects to Export", padding=10)
        selection_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(selection_frame, text="Available Effects:").pack()
        
        # Effects list with checkboxes
        export_effects_vars = {}
        export_effects_frame = ttk.Frame(selection_frame)
        export_effects_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        scrollbar = ttk.Scrollbar(export_effects_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        canvas = tk.Canvas(export_effects_frame, yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=canvas.yview)
        
        effects_container = ttk.Frame(canvas)
        canvas.create_window((0, 0), window=effects_container, anchor=tk.NW)
        widgets['canvas'] = canvas
        widgets['effects_container'] = effects_container
        
        # Get available effects and create checkboxes
        available_effects = MoshProPresetExporter.get_available_effects()
        for effect_name in available_effects:
            var = tk.BooleanVar(value=True)  # Default to checked
            export_effects_vars[effect_name] = var
            ttk.Checkbutton(
                effects_container, 
                text=effect_name, 
                variable=var
            ).pack(anchor=tk.W, padx=10, pady=2)
        
        # Update canvas scroll region
        effects_container.update_idletasks()
        canvas.config(scrollregion=canvas.bbox("all"))
        
        widgets['export_effects_vars'] = export_effects_vars
        
        # Buttons frame
        buttons_frame = ttk.LabelFrame(parent_frame, text="Export Options", padding=10)
        buttons_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(buttons_frame, text="Preset Filename (without .pmpreset):").pack()
        export_filename_var = tk.StringVar()
        export_filename_entry = ttk.Entry(buttons_frame, textvariable=export_filename_var, width=30)
        export_filename_entry.pack(padx=5, pady=5)
        widgets['export_filename_var'] = export_filename_var
        widgets['export_filename_entry'] = export_filename_entry
        
        # Select All / Deselect All buttons
        select_frame = ttk.Frame(buttons_frame)
        select_frame.pack(fill=tk.X, padx=5, pady=5)
        select_all_btn = ttk.Button(select_frame, text="Select All")
        select_all_btn.pack(side=tk.LEFT, padx=2)
        widgets['select_all_btn'] = select_all_btn
        
        deselect_all_btn = ttk.Button(select_frame, text="Deselect All")
        deselect_all_btn.pack(side=tk.LEFT, padx=2)
        widgets['deselect_all_btn'] = deselect_all_btn
        
        # Export button
        export_btn = ttk.Button(buttons_frame, text="Export to MoshPro")
        export_btn.pack(pady=10)
        widgets['export_btn'] = export_btn
        
        # Status label
        export_status_label = ttk.Label(buttons_frame, text="Ready to export", foreground="blue")
        export_status_label.pack(pady=5)
        widgets['export_status_label'] = export_status_label
        
        return widgets

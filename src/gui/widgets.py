"""
GUI widget builders for effects configuration.

Contains methods for building UI tabs and widget layouts.
"""

import logging
from typing import Dict, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QFrame, QGroupBox, QHBoxLayout,
                             QLabel, QLineEdit, QListWidget, QPushButton, QSpinBox,
                             QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)
from qt_ui_kit import ScrollableFrame, set_role
from qt_ui_kit.theme import ACCENT_TEXT, FG_DIM, SPACE_MD, SPACE_SM, SPACE_XS

from .qt_support import WidgetVar, set_char_width, set_text_colour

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


# Item data role holding a tree row's hidden value (the Tk Treeview `values`).
VALUE_ROLE = Qt.ItemDataRole.UserRole

_CENTER = Qt.AlignmentFlag.AlignHCenter


def _group(title: str) -> tuple:
    """LabelFrame equivalent: a QGroupBox and its vertical layout."""
    box = QGroupBox(title)
    layout = QVBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(SPACE_XS)
    return box, layout


def _row(parent_layout: QVBoxLayout, *widgets: QWidget, stretch: bool = True) -> QWidget:
    """Horizontal row of widgets (left aligned) added to `parent_layout`."""
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(SPACE_XS)
    for widget in widgets:
        layout.addWidget(widget)
    if stretch:
        layout.addStretch(1)
    parent_layout.addWidget(row)
    return row


def _separator() -> QFrame:
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFixedHeight(1)
    return line


def _float_entry(value) -> tuple:
    """Entry holding a float (Tk DoubleVar + Entry): get() raises ValueError if not a number."""
    entry = QLineEdit(str(value))
    set_char_width(entry, 10)
    var = WidgetVar(lambda: float(entry.text()), lambda v: entry.setText(str(v)))
    return entry, var


def _int_spinbox(value: int, low: int = 0, high: int = 127) -> tuple:
    spin = QSpinBox()
    spin.setRange(low, high)
    spin.setValue(value)
    set_char_width(spin, 10)
    var = WidgetVar(spin.value, lambda v: spin.setValue(int(v)))
    return spin, var


def _tree(header_hidden: bool = True) -> QTreeWidget:
    """Single-column tree (Tk Treeview showing only the #0 text column)."""
    tree = QTreeWidget()
    tree.setColumnCount(1)
    tree.setHeaderHidden(header_hidden)
    tree.setRootIsDecorated(True)
    return tree


class MappingsTabBuilder:
    """Builds the continuous mappings configuration tab."""
    
    @staticmethod
    def build_tab(parent_frame: QWidget, moshpro_effects: Dict[str, MoshProEffect]) -> Dict:
        """
        Build the mappings tab UI.
        
        Returns dict with references to UI widgets.
        """
        widgets = {}
        page = QHBoxLayout(parent_frame)
        page.setContentsMargins(SPACE_SM, SPACE_SM, SPACE_SM, SPACE_SM)
        page.setSpacing(SPACE_SM)
        
        # Left panel: Available features
        left_frame, left = _group("Audio Features")
        page.addWidget(left_frame, 1)
        
        left.addWidget(QLabel("Select feature to map:"), 0, _CENTER)
        
        features_tree = _tree()
        left.addWidget(features_tree, 1)
        widgets['features_tree'] = features_tree
        
        # Populate feature tree
        for tier, features in AUDIO_FEATURES.items():
            tier_item = QTreeWidgetItem(features_tree, [tier])
            for feature_name, feature_desc in features.items():
                if tier != "EventFeatures":  # Skip event features in mappings
                    full_name = f"{tier.lower().split('features')[0]}.{feature_name}"
                    item = QTreeWidgetItem(tier_item, [f"{feature_name}\n  {feature_desc}"])
                    item.setData(0, VALUE_ROLE, full_name)
            tier_item.setExpanded(True)
        
        # Middle panel: Effect mapping configuration
        middle_frame, middle = _group("Configure Mapping")
        page.addWidget(middle_frame, 1)
        
        middle.addWidget(QLabel("Selected Feature:"), 0, _CENTER)
        selected_feature_label = QLabel("(None)")
        set_text_colour(selected_feature_label, ACCENT_TEXT)
        middle.addWidget(selected_feature_label, 0, _CENTER)
        widgets['selected_feature_label'] = selected_feature_label
        
        middle.addSpacing(SPACE_SM)
        middle.addWidget(_separator())
        middle.addSpacing(SPACE_SM)
        
        # Audio value range
        middle.addWidget(QLabel("Audio Value Range:"), 0, _CENTER)
        min_entry, mapping_min_val = _float_entry(0.0)
        max_entry, mapping_max_val = _float_entry(1.0)
        _row(middle, QLabel("Min:"), min_entry, QLabel("Max:"), max_entry)
        widgets['mapping_min_val'] = mapping_min_val
        widgets['mapping_max_val'] = mapping_max_val
        
        # Threshold
        middle.addWidget(QLabel("Threshold (optional):"), 0, _CENTER)
        threshold_entry, mapping_threshold = _float_entry(0.0)
        middle.addWidget(threshold_entry, 0, _CENTER)
        widgets['mapping_threshold'] = mapping_threshold
        
        # Randomness
        middle.addWidget(QLabel("Randomness (0-1):"), 0, _CENTER)
        randomness_entry, mapping_randomness = _float_entry(0.0)
        middle.addWidget(randomness_entry, 0, _CENTER)
        widgets['mapping_randomness'] = mapping_randomness
        
        # Effects selection
        middle.addSpacing(SPACE_SM)
        middle.addWidget(_separator())
        middle.addSpacing(SPACE_SM)
        middle.addWidget(QLabel("Associated Effects:"), 0, _CENTER)
        
        mapping_effects_tree = _tree()
        mapping_effects_tree.setRootIsDecorated(False)
        middle.addWidget(mapping_effects_tree, 1)
        widgets['mapping_effects_tree'] = mapping_effects_tree
        
        # Add / Remove Effect sit in their own row (not direct children of the panel)
        _row(middle, QPushButton("Add Effect"), QPushButton("Remove Effect"))
        
        # Save mapping
        middle.addSpacing(SPACE_SM)
        middle.addWidget(QPushButton("Save Mapping", middle_frame), 0, _CENTER)
        
        # Right panel: Existing mappings
        right_frame, right = _group("Saved Mappings")
        page.addWidget(right_frame, 1)
        
        mappings_list = QListWidget()
        right.addWidget(mappings_list, 1)
        widgets['mappings_list'] = mappings_list
        
        _row(right, QPushButton("Remove Mapping"))
        
        return widgets


class EnvelopesTabBuilder:
    """Builds the event envelopes configuration tab."""
    
    @staticmethod
    def build_tab(parent_frame: QWidget, moshpro_effects: Dict[str, MoshProEffect]) -> Dict:
        """
        Build the envelopes tab UI.
        
        Returns dict with references to UI widgets.
        """
        widgets = {}
        page = QHBoxLayout(parent_frame)
        page.setContentsMargins(SPACE_SM, SPACE_SM, SPACE_SM, SPACE_SM)
        page.setSpacing(SPACE_SM)
        
        # Left panel: Event types
        left_frame, left = _group("Event Types")
        page.addWidget(left_frame, 1)
        
        left.addWidget(QLabel("Available Events:"), 0, _CENTER)
        
        events_tree = _tree()
        left.addWidget(events_tree, 1)
        
        events_item = QTreeWidgetItem(events_tree, ["Events"])
        for text, value in (("onset - Percussive attack", "onset"), ("beat - Musical beat", "beat")):
            item = QTreeWidgetItem(events_item, [text])
            item.setData(0, VALUE_ROLE, value)
        events_item.setExpanded(True)
        
        widgets['events_tree'] = events_tree
        
        # Middle panel: Envelope configuration
        middle_frame, middle = _group("Configure Envelope")
        page.addWidget(middle_frame, 1)
        
        middle.addWidget(QLabel("Selected Event:"), 0, _CENTER)
        selected_event_label = QLabel("(None)")
        set_text_colour(selected_event_label, ACCENT_TEXT)
        middle.addWidget(selected_event_label, 0, _CENTER)
        widgets['selected_event_label'] = selected_event_label
        
        middle.addSpacing(SPACE_SM)
        middle.addWidget(_separator())
        middle.addSpacing(SPACE_SM)
        
        # Effect selection (editable, like the Tk combobox)
        middle.addWidget(QLabel("Effect:"), 0, _CENTER)
        envelope_effect_combo = QComboBox()
        envelope_effect_combo.setEditable(True)
        envelope_effect_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        envelope_effect_combo.addItems(list(moshpro_effects.keys()))
        envelope_effect_combo.setCurrentIndex(-1)
        envelope_effect_combo.setEditText("")
        middle.addWidget(envelope_effect_combo)
        widgets['envelope_effect_var'] = WidgetVar(envelope_effect_combo.currentText,
                                                   envelope_effect_combo.setEditText)
        widgets['envelope_effect_combo'] = envelope_effect_combo
        
        # MIDI value range
        middle.addWidget(QLabel("MIDI Value Range:"), 0, _CENTER)
        min_spin, envelope_min_val = _int_spinbox(0)
        max_spin, envelope_max_val = _int_spinbox(127)
        _row(middle, QLabel("Min:"), min_spin, QLabel("Max:"), max_spin)
        widgets['envelope_min_val'] = envelope_min_val
        widgets['envelope_max_val'] = envelope_max_val
        
        # Duration
        middle.addWidget(QLabel("Duration (ms):"), 0, _CENTER)
        duration_entry, envelope_duration = _float_entry(100.0)
        middle.addWidget(duration_entry, 0, _CENTER)
        widgets['envelope_duration'] = envelope_duration
        
        # Save envelope
        middle.addSpacing(SPACE_SM)
        middle.addWidget(QPushButton("Save Envelope", middle_frame), 0, _CENTER)
        middle.addStretch(1)
        
        # Right panel: Existing envelopes
        right_frame, right = _group("Saved Envelopes")
        page.addWidget(right_frame, 1)
        
        envelopes_list = QListWidget()
        right.addWidget(envelopes_list, 1)
        widgets['envelopes_list'] = envelopes_list
        
        _row(right, QPushButton("Remove Envelope"))
        
        return widgets


class ExportTabBuilder:
    """Builds the export to MoshPro tab."""
    
    @staticmethod
    def build_tab(parent_frame: QWidget) -> Dict:
        """
        Build the export tab UI.
        
        Returns dict with references to UI widgets.
        """
        widgets = {}
        page = QVBoxLayout(parent_frame)
        page.setContentsMargins(SPACE_SM, SPACE_SM, SPACE_SM, SPACE_SM)
        page.setSpacing(SPACE_SM)
        
        # Top info frame
        info_frame, info = _group("Export Information")
        page.addWidget(info_frame)
        
        info_text = (
            "Export your visual effects configuration to a MoshPro preset file (.pmpreset).\n"
            "The file will be saved to: C:\\Users\\[User]\\AppData\\Roaming\\Mosh-Pro\\Presets\\Special Configs\\\n"
            "Select which effects to include in your preset:"
        )
        info.addWidget(QLabel(info_text), 0, _CENTER)
        
        # Check MoshPro directory
        if not MoshProPresetExporter.verify_export_path():
            warning_text = "⚠️ Warning: MoshPro presets directory not found. Make sure MoshPro is installed."
            warning_label = QLabel(warning_text)
            set_role(warning_label, "danger")
            info.addWidget(warning_label, 0, _CENTER)
        
        bottom = QHBoxLayout()
        bottom.setSpacing(SPACE_SM)
        page.addLayout(bottom, 1)
        
        # Effects selection frame
        selection_frame, selection = _group("Select Effects to Export")
        bottom.addWidget(selection_frame, 1)
        
        selection.addWidget(QLabel("Available Effects:"), 0, _CENTER)
        
        # Effects list with checkboxes
        export_effects_vars = {}
        export_effects_frame = ScrollableFrame(padding=0, spacing=SPACE_XS)
        selection.addWidget(export_effects_frame, 1)
        
        effects_container = export_effects_frame.get_frame()
        effects_layout = export_effects_frame.get_layout()
        effects_layout.setContentsMargins(SPACE_MD, SPACE_XS, SPACE_MD, SPACE_XS)
        # The Tk version exposed the scrolling canvas; the scroll area is its counterpart.
        widgets['canvas'] = export_effects_frame
        widgets['effects_container'] = effects_container
        
        # Get available effects and create checkboxes
        available_effects = MoshProPresetExporter.get_available_effects()
        for effect_name in available_effects:
            check = QCheckBox(effect_name)
            check.setChecked(True)  # Default to checked
            export_effects_vars[effect_name] = WidgetVar(check.isChecked, check.setChecked)
            effects_layout.addWidget(check)
        
        widgets['export_effects_vars'] = export_effects_vars
        
        # Buttons frame
        buttons_frame, buttons = _group("Export Options")
        bottom.addWidget(buttons_frame, 1)
        
        buttons.addWidget(QLabel("Preset Filename (without .pmpreset):"), 0, _CENTER)
        export_filename_entry = QLineEdit()
        set_char_width(export_filename_entry, 30)
        buttons.addWidget(export_filename_entry, 0, _CENTER)
        widgets['export_filename_var'] = WidgetVar(export_filename_entry.text, export_filename_entry.setText)
        widgets['export_filename_entry'] = export_filename_entry
        
        # Select All / Deselect All buttons
        select_all_btn = QPushButton("Select All")
        deselect_all_btn = QPushButton("Deselect All")
        _row(buttons, select_all_btn, deselect_all_btn)
        widgets['select_all_btn'] = select_all_btn
        widgets['deselect_all_btn'] = deselect_all_btn
        
        # Export button
        buttons.addSpacing(SPACE_SM)
        export_btn = QPushButton("Export to MoshPro")
        buttons.addWidget(export_btn, 0, _CENTER)
        widgets['export_btn'] = export_btn
        
        # Status label
        export_status_label = QLabel("Ready to export")
        set_text_colour(export_status_label, FG_DIM)
        buttons.addWidget(export_status_label, 0, _CENTER)
        widgets['export_status_label'] = export_status_label
        buttons.addStretch(1)
        
        return widgets

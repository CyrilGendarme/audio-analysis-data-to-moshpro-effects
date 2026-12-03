"""
GUI for configuring visual effects and audio-to-MIDI mappings.

Allows users to:
- Select/create visual effects configurations
- Map audio features to MoshPro effects
- Configure continuous mappings (AudioDataMapping)
- Configure event-driven effects (EventEnvelope)
- Save and load configurations
"""

import logging
import shutil
from pathlib import Path
from typing import Any, Dict, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QComboBox, QDialog, QInputDialog, QLabel, QLineEdit,
                             QMessageBox, QPushButton, QTreeWidgetItem,
                             QWidget)
from qt_ui_kit import AppShell, vbox
from qt_ui_kit.theme import DANGER, FG_DIM, SPACE_MD, SPACE_XL, SPACE_XS, SUCCESS

from ..config import ConfigLoader, MoshProPresetExporter
from ..config.loader import DEFAULT_EFFECTS_PATH
from ..effects import available as available_moshpro_effects
from ..effects import get_all_channel_code_pairs
from ..types import (AudioDataMapping, EffectMapping, EventEnvelope,
                     MoshProEffect)
from .file_operations import (ConfigCodeGenerator, ConfigFileOperations,
                              item_matches_envelope, item_matches_field)
from .qt_support import (WidgetVar, ensure_app, install_excepthook,
                         set_char_width, set_text_colour)
from .widgets import (AUDIO_FEATURES, VALUE_ROLE, EnvelopesTabBuilder,
                      ExportTabBuilder, MappingsTabBuilder)

logger = logging.getLogger(__name__)


class EffectsConfigGUI:
    """Main GUI for effects configuration."""

    def __init__(self, parent: Optional[QWidget] = None):
        # Load available MoshPro effects
        self.moshpro_effects = self._load_moshpro_effects()

        self.config_path = DEFAULT_EFFECTS_PATH

        self._build_ui(parent)
        self._load_config_list()

    def _build_ui(self, parent: Optional[QWidget] = None):
        """Build the main UI."""
        # Kit shell: header (title, config selection and management) + notebook + status bar
        self.shell = AppShell("Visual Effects Configuration", parent=parent)
        self.root = self.shell  # the main window (was the Tk root)
        self.shell.resize(1200, 800)
        header_layout = self.shell.header.layout()

        # Config selection sits right after the title, on the left of the header
        config_label = QLabel("Config:")
        set_text_colour(config_label, FG_DIM)
        self.config_combo = QComboBox()
        self.config_combo.setEditable(True)
        self.config_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        set_char_width(self.config_combo, 30)
        self.config_combo.activated.connect(lambda _index: self._on_config_selected())
        header_layout.insertSpacing(1, SPACE_XL)
        header_layout.insertWidget(2, config_label)
        header_layout.insertWidget(3, self.config_combo)
        self.current_config_name = WidgetVar(self.config_combo.currentText, self.config_combo.setEditText)

        # Header buttons are added right to left: New Config, Delete Config, Reload
        self.shell.add_header_button("Reload", self._load_config_list, variant=None)
        self.shell.add_header_button("Delete Config", self._delete_config, variant="danger")
        self.shell.add_header_button("New Config", self._create_new_config)

        # Main content: Notebook with tabs
        notebook = self.shell.notebook

        # Tab 1: Continuous Mappings
        mappings_frame = QWidget()
        notebook.addTab(mappings_frame, "Continuous Mappings")
        self.mappings_w = MappingsTabBuilder.build_tab(mappings_frame, self.moshpro_effects)
        self._bind_mappings_handlers()

        # Tab 2: Event Envelopes
        envelopes_frame = QWidget()
        notebook.addTab(envelopes_frame, "Event Envelopes")
        self.envelopes_w = EnvelopesTabBuilder.build_tab(envelopes_frame, self.moshpro_effects)
        self._bind_envelopes_handlers()

        # Tab 3: Export to MoshPro
        export_frame = QWidget()
        notebook.addTab(export_frame, "Export to MoshPro")
        self.export_w = ExportTabBuilder.build_tab(export_frame)
        self._bind_export_handlers()

    @staticmethod
    def _direct_children(widget: QWidget, kind):
        return widget.findChildren(kind, options=Qt.FindChildOption.FindDirectChildrenOnly)

    @staticmethod
    def _connect(button: QPushButton, handler) -> None:
        button.clicked.connect(lambda _checked=False: handler())

    def _bind_mappings_handlers(self):
        """Bind event handlers for mappings tab."""
        w = self.mappings_w
        w['features_tree'].itemSelectionChanged.connect(self._on_feature_selected)
        # Find and bind buttons (direct children of the panel only, as in the Tk version)
        for child in self._direct_children(w['selected_feature_label'].parentWidget(), QPushButton):
            if child.text() == 'Add Effect':
                self._connect(child, self._add_mapping_effect)
            elif child.text() == 'Remove Effect':
                self._connect(child, self._remove_mapping_effect)
            elif child.text() == 'Save Mapping':
                self._connect(child, self._save_mapping)

        w['mappings_list'].itemSelectionChanged.connect(self._on_mapping_selected)
        # Find and bind remove mapping button
        for child in self._direct_children(w['mappings_list'].parentWidget(), QWidget):
            for subchild in self._direct_children(child, QPushButton):
                if subchild.text() == 'Remove Mapping':
                    self._connect(subchild, self._remove_mapping)

    def _bind_envelopes_handlers(self):
        """Bind event handlers for envelopes tab."""
        w = self.envelopes_w
        w['events_tree'].itemSelectionChanged.connect(self._on_event_selected)
        # Find and bind save button
        for child in self._direct_children(w['selected_event_label'].parentWidget(), QPushButton):
            if child.text() == 'Save Envelope':
                self._connect(child, self._save_envelope)

        w['envelopes_list'].itemSelectionChanged.connect(self._on_envelope_selected)
        # Find and bind remove button
        for child in self._direct_children(w['envelopes_list'].parentWidget(), QWidget):
            for subchild in self._direct_children(child, QPushButton):
                if subchild.text() == 'Remove Envelope':
                    self._connect(subchild, self._remove_envelope)

    def _bind_export_handlers(self):
        """Bind event handlers for export tab."""
        w = self.export_w
        self._connect(w['select_all_btn'], self._select_all_effects)
        self._connect(w['deselect_all_btn'], self._deselect_all_effects)
        self._connect(w['export_btn'], self._export_to_moshpro)

    def _load_moshpro_effects(self) -> Dict[str, MoshProEffect]:
        """Load all available MoshPro effects."""
        effects = {}
        for attr_name in dir(available_moshpro_effects):
            attr = getattr(available_moshpro_effects, attr_name)
            if isinstance(attr, list) and len(attr) > 0 and isinstance(attr[0], MoshProEffect):
                effect = attr[0]
                effects[effect.effect_name] = effect
        return effects

    def _load_config_list(self):
        """Load list of available configurations."""
        configs = []
        if self.config_path.exists():
            for folder in self.config_path.iterdir():
                if folder.is_dir() and not folder.name.startswith(("_", ".")):
                    configs.append(folder.name)
        current = self.config_combo.currentText()
        self.config_combo.clear()
        self.config_combo.addItems(sorted(configs))
        self.config_combo.setEditText(current)  # like Tk: new values keep the entry text

    def _on_config_selected(self, event=None):
        """Load selected configuration."""
        config_name = self.current_config_name.get()
        if not config_name:
            return
        try:
            config_data = ConfigLoader.load_visual_effects_config(config_name)
            self._display_config(config_data)
        except Exception as e:
            QMessageBox.critical(self.root, "Error", f"Failed to load config: {e}")

    def _display_config(self, config_data: Dict[str, Any]):
        """Display configuration in the UI."""
        # Display mappings
        w = self.mappings_w
        w['mappings_list'].clear()
        for tier, tier_config in config_data.items():
            if tier.startswith("__") or not isinstance(tier_config, dict):
                continue
            for mapping in tier_config.get("data", []):
                if isinstance(mapping, AudioDataMapping):
                    w['mappings_list'].addItem(f"{mapping.analysis_field}")

        # Display envelopes
        w = self.envelopes_w
        w['envelopes_list'].clear()
        for envelope in config_data.get("__envelopes__", []):
            if isinstance(envelope, EventEnvelope):
                w['envelopes_list'].addItem(
                    f"{envelope.event_type} → {envelope.effect.effect_name} ({envelope.duration_ms}ms)"
                )

    def _create_new_config(self):
        """Create a new configuration."""
        dialog = QDialog(self.root)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.setWindowTitle("New Configuration")
        self._new_config_dialog = dialog  # non-modal, like the Tk Toplevel

        name_entry = QLineEdit()
        set_char_width(name_entry, 30)
        create_btn = QPushButton("Create")
        center = Qt.AlignmentFlag.AlignHCenter
        layout = vbox(margins=SPACE_MD, spacing=SPACE_XS, parent=dialog)
        layout.addWidget(QLabel("Config Name:"), 0, center)
        layout.addWidget(name_entry, 0, center)
        layout.addSpacing(SPACE_XS)
        layout.addWidget(create_btn, 0, center)

        def create():
            name = name_entry.text().strip()
            if not name:
                QMessageBox.warning(self.root, "Error", "Config name cannot be empty")
                return

            config_dir = self.config_path / name
            if config_dir.exists():
                QMessageBox.warning(self.root, "Error", "Config already exists")
                return

            config_dir.mkdir(parents=True, exist_ok=True)

            # Create tier files
            for tier in ["fast", "medium", "slow", "bpm_beat"]:
                tier_file = config_dir / f"{tier}.py"
                tier_file.write_text(f'"""{tier} features configuration."""\n\nMAPPINGS = []\nEVENT_ENVELOPES = []\nTRIGGERS = []\n')

            QMessageBox.information(self.root, "Success", f"Config '{name}' created")
            self._load_config_list()
            self.current_config_name.set(name)
            self._on_config_selected()
            dialog.close()

        self._connect(create_btn, create)
        dialog.show()

    def _delete_config(self):
        """Delete selected configuration."""
        config_name = self.current_config_name.get()
        if not config_name:
            QMessageBox.warning(self.root, "Error", "No config selected")
            return

        if _ask_yes_no(self.root, "Confirm", f"Delete '{config_name}'?"):
            config_dir = self.config_path / config_name
            shutil.rmtree(config_dir)
            self._load_config_list()
            QMessageBox.information(self.root, "Success", "Config deleted")

    def _on_feature_selected(self, event=None):
        """Handle feature selection."""
        w = self.mappings_w
        selection = w['features_tree'].selectedItems()
        if selection:
            value = selection[0].data(0, VALUE_ROLE)
            if value:
                w['selected_feature_label'].setText(value)

    def _add_mapping_effect(self):
        """Add an effect to the current mapping."""
        effect_name, ok = QInputDialog.getText(self.root, "Add Effect", "Enter effect name:")
        if ok and effect_name and effect_name in self.moshpro_effects:
            self.mappings_w['mapping_effects_tree'].addTopLevelItem(QTreeWidgetItem([effect_name]))

    def _remove_mapping_effect(self):
        """Remove selected effect from mapping."""
        w = self.mappings_w
        tree = w['mapping_effects_tree']
        selection = tree.selectedItems()
        if selection:
            tree.takeTopLevelItem(tree.indexOfTopLevelItem(selection[0]))

    def _save_mapping(self):
        """Save the current mapping configuration to file."""
        w = self.mappings_w
        feature_name = w['selected_feature_label'].text()
        if feature_name == "(None)":
            QMessageBox.warning(self.root, "Error", "No feature selected")
            return

        config_name = self.current_config_name.get()
        if not config_name:
            QMessageBox.warning(self.root, "Error", "No config selected")
            return

        # Get effects from tree
        effects = []
        effect_names = []
        tree = w['mapping_effects_tree']
        for index in range(tree.topLevelItemCount()):
            effect_name = tree.topLevelItem(index).text(0)
            if effect_name in self.moshpro_effects:
                effects.append(self.moshpro_effects[effect_name])
                effect_names.append(effect_name)

        if not effects:
            QMessageBox.warning(self.root, "Error", "No effects selected")
            return

        # Create mapping
        mapping = AudioDataMapping(
            analysis_field=feature_name,
            possible_effects=[
                EffectMapping(
                    min_value=w['mapping_min_val'].get(),
                    max_value=w['mapping_max_val'].get(),
                    effect=effects,
                    threshold=w['mapping_threshold'].get() if w['mapping_threshold'].get() else None,
                    randomness=w['mapping_randomness'].get(),
                )
            ]
        )

        # Determine tier and save
        tier = ConfigCodeGenerator.get_tier_from_feature(feature_name)
        try:
            file_content = ConfigFileOperations.read_tier_file(self.config_path, config_name, tier)
            file_content = ConfigFileOperations.add_imports_to_file(file_content, effect_names)
            _, items, _ = ConfigFileOperations.parse_list_content(file_content, "MAPPINGS")
            mapping_code = ConfigCodeGenerator.mapping_to_code(mapping, config_name)
            new_content = ConfigFileOperations.replace_list(file_content, "MAPPINGS", items + [mapping_code])

            ConfigFileOperations.write_tier_file(self.config_path, config_name, tier, new_content)
            QMessageBox.information(self.root, "Success", f"Mapping saved for {feature_name}")

            w['mapping_effects_tree'].clear()
            w['mapping_min_val'].set(0.0)
            w['mapping_max_val'].set(1.0)
            w['mapping_threshold'].set("")
            w['mapping_randomness'].set(0.0)
            w['selected_feature_label'].setText("(None)")
            self._on_config_selected()
        except Exception as e:
            logger.exception(f"Error saving mapping: {e}")
            QMessageBox.critical(self.root, "Error", f"Failed to save mapping: {e}")

    def _remove_mapping(self):
        """Remove selected mapping."""
        w = self.mappings_w
        selection = [index.row() for index in w['mappings_list'].selectedIndexes()]
        if not selection:
            QMessageBox.warning(self.root, "Error", "No mapping selected")
            return

        config_name = self.current_config_name.get()
        if not config_name:
            QMessageBox.warning(self.root, "Error", "No config selected")
            return

        try:
            feature_name = w['mappings_list'].item(selection[0]).text().strip()
            tier = ConfigCodeGenerator.get_tier_from_feature(feature_name)
            file_content = ConfigFileOperations.read_tier_file(self.config_path, config_name, tier)
            _, items, _ = ConfigFileOperations.parse_list_content(file_content, "MAPPINGS")
            filtered_items = [item for item in items if not item_matches_field(item, feature_name)]
            new_content = ConfigFileOperations.replace_list(file_content, "MAPPINGS", filtered_items)

            ConfigFileOperations.write_tier_file(self.config_path, config_name, tier, new_content)
            QMessageBox.information(self.root, "Success", f"Mapping removed for {feature_name}")
            self._on_config_selected()
        except Exception as e:
            logger.exception(f"Error removing mapping: {e}")
            QMessageBox.critical(self.root, "Error", f"Failed to remove mapping: {e}")

    def _on_event_selected(self, event=None):
        """Handle event selection."""
        w = self.envelopes_w
        selection = w['events_tree'].selectedItems()
        if selection:
            value = selection[0].data(0, VALUE_ROLE)
            if value:
                w['selected_event_label'].setText(value)

    def _save_envelope(self):
        """Save the current envelope configuration to file."""
        w = self.envelopes_w
        event_type = w['selected_event_label'].text()
        if event_type == "(None)":
            QMessageBox.warning(self.root, "Error", "No event selected")
            return

        effect_name = w['envelope_effect_var'].get()
        if not effect_name or effect_name not in self.moshpro_effects:
            QMessageBox.warning(self.root, "Error", "No valid effect selected")
            return

        config_name = self.current_config_name.get()
        if not config_name:
            QMessageBox.warning(self.root, "Error", "No config selected")
            return

        try:
            envelope = EventEnvelope(
                event_type=event_type,
                effect=self.moshpro_effects[effect_name],
                midi_min=w['envelope_min_val'].get(),
                midi_max=w['envelope_max_val'].get(),
                duration_ms=w['envelope_duration'].get(),
            )

            tier = "bpm_beat"
            file_content = ConfigFileOperations.read_tier_file(self.config_path, config_name, tier)
            file_content = ConfigFileOperations.add_imports_to_file(file_content, [effect_name])
            _, items, _ = ConfigFileOperations.parse_list_content(file_content, "EVENT_ENVELOPES")
            envelope_code = ConfigCodeGenerator.envelope_to_code(envelope)
            new_content = ConfigFileOperations.replace_list(file_content, "EVENT_ENVELOPES", items + [envelope_code])

            ConfigFileOperations.write_tier_file(self.config_path, config_name, tier, new_content)
            QMessageBox.information(self.root, "Success", f"Envelope saved for {event_type} event")

            w['envelope_effect_var'].set("")
            w['envelope_min_val'].set(0)
            w['envelope_max_val'].set(127)
            w['envelope_duration'].set(100.0)
            w['selected_event_label'].setText("(None)")
            self._on_config_selected()
        except Exception as e:
            logger.exception(f"Error saving envelope: {e}")
            QMessageBox.critical(self.root, "Error", f"Failed to save envelope: {e}")

    def _remove_envelope(self):
        """Remove selected envelope."""
        w = self.envelopes_w
        selection = [index.row() for index in w['envelopes_list'].selectedIndexes()]
        if not selection:
            QMessageBox.warning(self.root, "Error", "No envelope selected")
            return

        config_name = self.current_config_name.get()
        if not config_name:
            QMessageBox.warning(self.root, "Error", "No config selected")
            return

        try:
            selected_text = w['envelopes_list'].item(selection[0]).text()
            parts = selected_text.split(" → ")
            if len(parts) < 2:
                QMessageBox.warning(self.root, "Error", "Could not parse envelope")
                return

            event_type = parts[0].strip()
            effect_part = parts[1].split("(")[0].strip()

            removed = False
            for tier in ("fast", "medium", "slow", "bpm_beat"):
                if not (self.config_path / config_name / f"{tier}.py").exists():
                    continue
                file_content = ConfigFileOperations.read_tier_file(self.config_path, config_name, tier)
                _, items, _ = ConfigFileOperations.parse_list_content(file_content, "EVENT_ENVELOPES")
                filtered_items = [item for item in items if not item_matches_envelope(item, event_type, effect_part)]
                if len(filtered_items) != len(items):
                    new_content = ConfigFileOperations.replace_list(file_content, "EVENT_ENVELOPES", filtered_items)
                    ConfigFileOperations.write_tier_file(self.config_path, config_name, tier, new_content)
                    removed = True
                    break
            if not removed:
                QMessageBox.warning(self.root, "Error", "Envelope not found in config files")
                return
            QMessageBox.information(self.root, "Success", "Envelope removed")
            self._on_config_selected()
        except Exception as e:
            logger.exception(f"Error removing envelope: {e}")
            QMessageBox.critical(self.root, "Error", f"Failed to remove envelope: {e}")

    def _on_mapping_selected(self, event=None):
        """Handle mapping selection."""
        pass

    def _on_envelope_selected(self, event=None):
        """Handle envelope selection."""
        pass

    def _select_all_effects(self):
        """Select all effects."""
        w = self.export_w
        for var in w['export_effects_vars'].values():
            var.set(True)

    def _deselect_all_effects(self):
        """Deselect all effects."""
        w = self.export_w
        for var in w['export_effects_vars'].values():
            var.set(False)

    def _export_to_moshpro(self):
        """Export configuration to MoshPro preset file."""
        w = self.export_w
        config_name = self.current_config_name.get()
        if not config_name:
            QMessageBox.warning(self.root, "Error", "No configuration selected")
            return

        selected_effects = [name for name, var in w['export_effects_vars'].items() if var.get()]
        if not selected_effects:
            QMessageBox.warning(self.root, "Error", "Please select at least one effect to export")
            return

        output_filename = w['export_filename_var'].get().strip() or config_name

        try:
            export_path = MoshProPresetExporter.export_config(
                config_name=config_name,
                effects_list=selected_effects,
                output_filename=output_filename
            )

            _set_status(w['export_status_label'], f"✓ Exported to: {export_path.name}", SUCCESS)
            QMessageBox.information(
                self.root,
                "Export Successful",
                f"Preset exported successfully!\n\nFile: {export_path}\n\n"
                f"Saved {len(selected_effects)} effects to your MoshPro presets.\n"
                f"You can now import this preset in MoshPro."
            )
        except FileNotFoundError as e:
            _set_status(w['export_status_label'], "Export failed - directory not found", DANGER)
            QMessageBox.critical(self.root, "Export Error", f"MoshPro presets directory not found:\n{e}")
        except ValueError as e:
            _set_status(w['export_status_label'], "Export failed - invalid effects", DANGER)
            QMessageBox.critical(self.root, "Export Error", f"Invalid effects selected:\n{e}")
        except Exception as e:
            _set_status(w['export_status_label'], f"Export failed: {str(e)}", DANGER)
            logger.exception("Error exporting to MoshPro")
            QMessageBox.critical(self.root, "Export Error", f"Failed to export preset:\n{e}")


def _set_status(label: QLabel, text: str, colour: str) -> None:
    label.setText(text)
    set_text_colour(label, colour)


def _ask_yes_no(parent: QWidget, title: str, message: str) -> bool:
    answer = QMessageBox.question(parent, title, message,
                                  QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    return answer == QMessageBox.StandardButton.Yes


def launch_effects_config_gui():
    """Launch the effects configuration GUI."""
    app = ensure_app()
    install_excepthook()
    gui = EffectsConfigGUI()
    # Free the window on close, while the QApplication still exists (signal lambdas
    # referencing the GUI would otherwise keep it alive until interpreter exit).
    gui.shell.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    gui.shell.show()
    app.exec()


if __name__ == "__main__":
    launch_effects_config_gui()

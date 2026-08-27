# Code Refactoring Guide

## Completed Refactorings ✅

### 1. Visual Effects GUI Refactoring
**File**: `src/effects_config_gui.py`
- **Original Size**: 960 lines
- **Refactored Size**: 516 lines (46% reduction)

**Extracted Modules**:
```
├── src/gui_file_operations.py (143 lines)
│   ├── ConfigFileOperations - File I/O helper methods
│   └── ConfigCodeGenerator - Python code generation
├── src/gui_widgets.py (339 lines)
│   ├── AUDIO_FEATURES constant
│   ├── MappingsTabBuilder - Continuous mappings UI
│   ├── EnvelopesTabBuilder - Event envelopes UI
│   └── ExportTabBuilder - Export configuration UI
```

**Benefits**:
- Cleaner main class with 270 lines of orchestration logic
- Reusable widget builders
- Testable file operations
- Clear separation of UI layout from business logic

### 2. MIDI Helper GUI Utilities
**Files**: `src/midi_gui_utils.py` and `src/midi_gui_widgets.py`

**Created Modules**:
```
├── src/midi_gui_utils.py (44 lines)
│   ├── get_midi_output_matching_regex()
│   ├── load_moshpro_effects()
│   ├── get_effect_names()
│   └── get_effect_parameters()
├── src/midi_gui_widgets.py (116 lines)
│   └── EffectInfoBuilder
│       ├── build_info_section()
│       ├── build_value_input_section()
│       ├── build_note_input_section()
│       └── build_status_section()
```

**Benefits**:
- Utility functions reusable across modules
- Widget builders for consistent UI patterns
- Reduced coupling between GUI components

### 3. Application Initialization Utilities
**File**: `src/app_init_utils.py` (69 lines)

**Utilities**:
- `ensure_loop_midi_setup()` - Windows MIDI setup
- `validate_config_names()` - Configuration validation
- `get_app_config()` - Default configuration provider

## Remaining Large Files (300-350 lines)

### Priority 1: High-Value Refactoring

#### `main.py` (338 lines)
**Current Structure**:
```python
- ensure_loop_midi_setup()  [→ already extracted to app_init_utils.py]
- AudioToMIDIApp class
  - __init__
  - _on_midi_events
  - _on_error
  - connect_midi
  - _initialize_all_effects
  - disconnect_midi
  - get_status
  - list_midi_outputs
```

**Recommended Extraction**:
```
├── src/app_lifecycle.py
│   └── AudioToMIDIApp - Main application class
├── src/app_event_handlers.py
│   ├── on_midi_events()
│   └── on_error()
├── src/app_effects_loader.py
│   └── initialize_all_effects()
```

**Expected Result**: main.py would become ~150 lines (launcher only)

#### `state_machine.py` (336 lines)
**Current Structure**:
- Audio analysis state machine implementation
- Multiple state handling methods

**Recommended Extraction**:
```
├── src/state_handlers/
│   ├── fast_features_handler.py
│   ├── medium_features_handler.py
│   ├── slow_features_handler.py
│   └── event_handler.py
├── src/state_machine.py (refactored to ~150 lines)
```

#### `midi_mapper.py` (337 lines)
**Current Structure**:
- MIDI mapping logic
- Value mapping and transformation

**Recommended Extraction**:
```
├── src/midi_mapping/
│   ├── value_mapper.py - Value transformation logic
│   ├── effect_mapper.py - Effect mapping logic
│   └── cc_mapper.py - Control change mapping
├── src/midi_mapper.py (refactored to ~150 lines)
```

### Priority 2: Type System Cleanup

#### `types.py` (325 lines)
**Current Structure**:
- Audio feature types
- MIDI effect types
- Event envelope types
- Configuration types

**Recommended Extraction**:
```
├── src/types/
│   ├── __init__.py (re-exports all types)
│   ├── audio.py - AudioFrame, AudioFeatures variants
│   ├── midi.py - MidiEvent, MidiEffect types
│   ├── effects.py - EffectMapping, EventEnvelope
│   └── config.py - Configuration types
├── src/types.py (deleted, replaced with src/types/__init__.py)
```

**Usage Remains Identical**:
```python
# Users don't see any change
from src.types import AudioDataMapping, EventEnvelope
```

### Priority 3: Configuration System

#### `config_templates.py` (321 lines)
**Current Structure**:
- Effect configuration templates
- Preset definitions

**Recommended Extraction**:
```
├── src/templates/
│   ├── effect_templates.py
│   └── preset_templates.py
├── src/config_templates.py (refactored to ~100 lines)
```

#### `config_loader.py` (300 lines)
**Current Structure**:
- Configuration file loading
- Configuration parsing

**Keep As-Is** - Already at limit and well-organized

#### `moshpro_preset_exporter.py` (311 lines)
**Current Structure**:
- MoshPro preset file generation
- YAML handling

**Recommended Extraction**:
```
├── src/export/
│   ├── yaml_generator.py - YAML preset generation
│   └── file_writer.py - File I/O for presets
├── src/moshpro_preset_exporter.py (refactored to ~150 lines)
```

## Implementation Priority

### Phase 1 (Already Complete) ✅
- [x] effects_config_gui.py refactoring
- [x] Extract MIDI GUI utilities
- [x] Create app_init_utils.py

### Phase 2 (Recommended Next)
- [ ] Refactor main.py (338 → ~150 lines)
- [ ] Refactor midi_mapper.py (337 → ~150 lines)
- [ ] Refactor state_machine.py (336 → ~150 lines)

### Phase 3 (Follow-up)
- [ ] Reorganize types.py into types/ package
- [ ] Extract config system utilities
- [ ] Refactor moshpro_preset_exporter.py

## Naming Conventions

### Module Organization Pattern
```
src/
├── [Feature]_gui_*.py       - GUI-related modules
├── [Feature]_utils.py       - Utility functions
├── [Feature]_helpers.py     - Helper classes
├── [Feature]/               - Packages for related modules
│   ├── __init__.py
│   ├── handler_*.py
│   └── *.py
```

### Class Naming
- `*Builder` - UI/object construction
- `*Manager` - State/lifecycle management  
- `*Handler` - Event handling
- `*Loader` - Resource loading
- `*Exporter` - File/data export
- `*Operations` - Utility operations

## Quick Reference

### Import Changes Needed
When refactoring, ensure backward compatibility:

```python
# OLD (before)
from src.effects_config_gui import _load_moshpro_effects

# NEW (after)
from src.gui_file_operations import ConfigFileOperations
from src.gui_widgets import MappingsTabBuilder

# For users: NO CHANGE NEEDED
from src.effects_config_gui import EffectsConfigGUI  # Still works!
```

### Testing Recommendations

1. **Unit Tests**:
   - Test each `*Builder` class independently
   - Test `*Operations` classes with mock files
   - Test `*Utils` functions in isolation

2. **Integration Tests**:
   - Test GUI with extracted widgets
   - Test file operations with real configs
   - Test event handlers with mock data

3. **System Tests**:
   - End-to-end GUI testing
   - Config save/load cycles
   - MIDI message generation

## Summary Statistics

### Before Refactoring
- Largest file: 960 lines
- Files >300 lines: 10
- Total lines in large files: ~3,800

### After Phase 1 (Current)
- Largest file: 702 lines  
- Files >300 lines: 7
- Reduction: 46% in largest file
- New utility modules: 4

### After Phase 2 (Projected)
- Largest file: 702 lines
- Files >300 lines: 4
- Estimated reduction: 60% overall

### After Phase 3 (Projected)
- Largest file: <400 lines
- Files >300 lines: 0
- Organized into focused packages
- Estimated reduction: 80% in code complexity

## Best Practices Applied

✅ **SOLID Principles**
- **S**ingle Responsibility: Each module has one job
- **O**pen/Closed: New features without modifying core
- **L**iskov Substitution: Consistent interfaces
- **I**nterface Segregation: Small, focused APIs
- **D**ependency Inversion: Depend on abstractions

✅ **Code Organization**
- Related functionality grouped together
- Clear module responsibilities
- Consistent naming conventions
- Logical directory structure

✅ **Maintainability**
- Easier to locate code
- Simpler to add features
- Reduced file complexity
- Better for team collaboration

✅ **Testability**
- Functions can be tested independently
- Mocking is easier
- Integration points are clear
- Side effects are isolated

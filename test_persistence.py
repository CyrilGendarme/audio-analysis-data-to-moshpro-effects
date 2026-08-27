#!/usr/bin/env python3
"""
Test script for verifying effects configuration GUI persistence.

This script tests the file persistence functionality without launching the GUI.
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.types import AudioDataMapping, EffectMapping, EventEnvelope
from src.available_moshpro_effects import RGB_SHIFT, WOBBLE, GLOW
from src.effects_config_gui import EffectsConfigGUI
import tempfile
import shutil


def test_tier_file_operations():
    """Test basic tier file read/write operations."""
    print("=" * 60)
    print("TEST 1: Tier File Operations")
    print("=" * 60)
    
    # Create temporary GUI instance
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()  # Hide the window
    
    try:
        gui = EffectsConfigGUI(root)
        
        # Create test config
        test_config_dir = gui.config_path / "test_persistence"
        test_config_dir.mkdir(parents=True, exist_ok=True)
        
        # Test reading a new tier file
        content = gui._read_tier_file("test_persistence", "fast")
        print(f"✓ Read new tier file (length: {len(content)} chars)")
        
        # Test writing a tier file
        test_content = content + "\n# Test comment\n"
        gui._write_tier_file("test_persistence", "fast", test_content)
        
        # Test reading it back
        read_back = gui._read_tier_file("test_persistence", "fast")
        assert "# Test comment" in read_back, "Written content not found in read file"
        print("✓ Wrote and read back tier file successfully")
        
        # Cleanup
        shutil.rmtree(test_config_dir)
        print("✓ Test config cleaned up")
        
    finally:
        root.destroy()


def test_list_parsing():
    """Test Python list content parsing."""
    print("\n" + "=" * 60)
    print("TEST 2: List Content Parsing")
    print("=" * 60)
    
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    
    try:
        gui = EffectsConfigGUI(root)
        
        # Create test file content
        test_content = '''"""Test file."""

from src.types import AudioDataMapping

MAPPINGS = [
    AudioDataMapping(analysis_field="fast.raw_energy", possible_effects=[]),
    AudioDataMapping(analysis_field="fast.energy_delta", possible_effects=[]),
]

EVENT_ENVELOPES = [
]

TRIGGERS = []
'''
        
        # Parse MAPPINGS
        before, items, after = gui._parse_list_content(test_content, "MAPPINGS")
        print(f"✓ Parsed MAPPINGS list: {len(items)} items")
        assert len(items) == 2, f"Expected 2 items, got {len(items)}"
        assert "fast.raw_energy" in items[0], "First mapping not found"
        
        # Parse EVENT_ENVELOPES
        before2, items2, after2 = gui._parse_list_content(test_content, "EVENT_ENVELOPES")
        print(f"✓ Parsed EVENT_ENVELOPES list: {len(items2)} items")
        assert len(items2) == 0, f"Expected 0 items, got {len(items2)}"
        
    finally:
        root.destroy()


def test_code_generation():
    """Test conversion of objects to Python code."""
    print("\n" + "=" * 60)
    print("TEST 3: Code Generation")
    print("=" * 60)
    
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    
    try:
        gui = EffectsConfigGUI(root)
        
        # Test mapping to code
        mapping = AudioDataMapping(
            analysis_field="fast.raw_energy",
            possible_effects=[
                EffectMapping(
                    min_value=0.0,
                    max_value=1.0,
                    effect=[WOBBLE[0]],
                    randomness=0.05,
                )
            ]
        )
        
        code = gui._mapping_to_code(mapping, "test_config")
        print(f"✓ Generated mapping code ({len(code)} chars)")
        assert "fast.raw_energy" in code, "Feature name not in generated code"
        assert "WOBBLE" in code, "Effect reference not in generated code"
        assert "0.05" in code, "Randomness value not in generated code"
        
        # Test envelope to code
        envelope = EventEnvelope(
            event_type="onset",
            effect=RGB_SHIFT[0],
            min_value=0,
            max_value=127,
            duration_ms=150,
        )
        
        env_code = gui._envelope_to_code(envelope)
        print(f"✓ Generated envelope code ({len(env_code)} chars)")
        assert "onset" in env_code, "Event type not in generated code"
        assert "RGB_SHIFT" in env_code, "Effect reference not in generated code"
        assert "150" in env_code, "Duration not in generated code"
        
    finally:
        root.destroy()


def test_import_handling():
    """Test import statement handling."""
    print("\n" + "=" * 60)
    print("TEST 4: Import Handling")
    print("=" * 60)
    
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    
    try:
        gui = EffectsConfigGUI(root)
        
        # Test file with no imports
        test_content = '''"""Test file."""

MAPPINGS = []
'''
        
        # Add imports
        updated = gui._add_imports_to_file(test_content, ["RGB_SHIFT", "WOBBLE"])
        print(f"✓ Added imports to file without them")
        assert "from src.types import" in updated, "Type imports not added"
        assert "from src.available_moshpro_effects import" in updated, "Effect imports not added"
        assert "RGB_SHIFT" in updated, "RGB_SHIFT import not added"
        assert "WOBBLE" in updated, "WOBBLE import not added"
        
        # Test file with existing imports
        test_content2 = '''"""Test file."""

from src.available_moshpro_effects import GLOW

MAPPINGS = []
'''
        
        updated2 = gui._add_imports_to_file(test_content2, ["RGB_SHIFT"])
        print(f"✓ Updated existing imports")
        assert "GLOW" in updated2, "Existing import lost"
        assert "RGB_SHIFT" in updated2, "New import not added"
        
    finally:
        root.destroy()


def test_tier_detection():
    """Test tier detection from feature names."""
    print("\n" + "=" * 60)
    print("TEST 5: Tier Detection")
    print("=" * 60)
    
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    
    try:
        gui = EffectsConfigGUI(root)
        
        assert gui._get_tier_from_feature("fast.raw_energy") == "fast"
        print("✓ Detected 'fast' tier from fast.raw_energy")
        
        assert gui._get_tier_from_feature("medium.bass_energy") == "medium"
        print("✓ Detected 'medium' tier from medium.bass_energy")
        
        assert gui._get_tier_from_feature("slow.estimated_bpm") == "slow"
        print("✓ Detected 'slow' tier from slow.estimated_bpm")
        
        assert gui._get_tier_from_feature("unknown_feature") == "fast"
        print("✓ Defaulted to 'fast' tier for unknown feature")
        
    finally:
        root.destroy()


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("Effects Configuration GUI - Persistence Tests")
    print("=" * 60)
    
    try:
        test_tier_file_operations()
        test_list_parsing()
        test_code_generation()
        test_import_handling()
        test_tier_detection()
        
        print("\n" + "=" * 60)
        print("✓ ALL TESTS PASSED")
        print("=" * 60)
        print("\nFile persistence is working correctly!")
        print("You can now safely save and load effects configurations.")
        
    except AssertionError as e:
        print(f"\n✗ TEST FAILED: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ UNEXPECTED ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

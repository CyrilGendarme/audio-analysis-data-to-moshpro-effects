"""
Example demonstrating MIDI value smoothing feature.

This script shows how smooth transitions work compared to sharp jumps.
Run this to visualize the difference in MIDI value changes.
"""

import asyncio
import logging

from src.midi import MIDIGenerator

# Configure logging to see detailed output
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def demo_sharp_vs_smooth():
    """Demonstrate sharp vs smooth MIDI transitions with dynamic step calculation."""
    
    # Create two generators for comparison
    generator_sharp = MIDIGenerator(smoothing_steps=0)  # No smoothing
    # With default smoothing_value_per_step=15, steps are calculated as: min(4, ceil(delta/15))
    generator_smooth = MIDIGenerator(
        smoothing_steps=4,
        smoothing_delay=0.05,
        smoothing_value_per_step=15,  # Default: ~1 step per 15 MIDI units
    )
    
    # Try to connect (will create virtual ports)
    if not generator_sharp.connect():
        logger.error("Failed to connect MIDI for sharp generator")
        return
    
    if not generator_smooth.connect():
        logger.error("Failed to connect MIDI for smooth generator")
        return
    
    try:
        print("\n" + "="*70)
        print("MIDI SMOOTHING DEMONSTRATION (DYNAMIC STEP CALCULATION)")
        print("="*70)
        
        # Demo 1: Sharp transition (no smoothing)
        print("\n[1] SHARP TRANSITION (smoothing_steps=0)")
        print("-" * 70)
        logger.info("Sending sharp MIDI transition: 20 → 80")
        generator_sharp.send_control_change(control=1, value=20, channel=0)
        generator_sharp.send_control_change(control=1, value=80, channel=0)
        await asyncio.sleep(1)
        
        # Demo 2: Dynamic smoothing - small delta
        print("\n[2] SMALL DELTA (14→33, delta=19)")
        print("-" * 70)
        print("With smoothing_value_per_step=15, delta=19 → steps=min(4, ceil(19/15))=2")
        logger.info("Sending smooth MIDI transition: 14 → 33 (delta=19)")
        generator_smooth.send_control_change(control=2, value=14, channel=0)
        await asyncio.sleep(0.2)
        generator_smooth.send_control_change(control=2, value=33, channel=0)
        await asyncio.sleep(1)
        
        # Demo 3: Dynamic smoothing - medium delta
        print("\n[3] MEDIUM DELTA (20→72, delta=52)")
        print("-" * 70)
        print("With smoothing_value_per_step=15, delta=52 → steps=min(4, ceil(52/15))=4")
        logger.info("Sending smooth MIDI transition: 20 → 72 (delta=52)")
        generator_smooth.send_control_change(control=3, value=20, channel=0)
        await asyncio.sleep(0.2)
        generator_smooth.send_control_change(control=3, value=72, channel=0)
        await asyncio.sleep(1)
        
        # Demo 4: Dynamic smoothing - large delta
        print("\n[4] LARGE DELTA (10→120, delta=110)")
        print("-" * 70)
        print("With smoothing_value_per_step=15, delta=110 → steps=min(4, ceil(110/15))=4 (capped)")
        logger.info("Sending smooth MIDI transition: 10 → 120 (delta=110)")
        generator_smooth.send_control_change(control=4, value=10, channel=0)
        await asyncio.sleep(0.2)
        generator_smooth.send_control_change(control=4, value=120, channel=0)
        await asyncio.sleep(1)
        
        # Demo 5: Adjust value_per_step for finer resolution
        print("\n[5] FINER RESOLUTION (smoothing_value_per_step=8)")
        print("-" * 70)
        print("With smoothing_value_per_step=8, more steps for same deltas")
        generator_smooth.set_smoothing(
            smoothing_steps=10,  # Increase max steps
            smoothing_delay=0.03,
            smoothing_value_per_step=8,  # Finer resolution: ~1 step per 8 MIDI units
        )
        
        logger.info("Sending smooth MIDI transition: 30 → 70 (delta=40)")
        print("With value_per_step=8, delta=40 → steps=min(10, ceil(40/8))=5")
        generator_smooth.send_control_change(control=5, value=30, channel=0)
        await asyncio.sleep(0.3)
        generator_smooth.send_control_change(control=5, value=70, channel=0)
        await asyncio.sleep(1)
        
        # Demo 6: Multiple CCs with different deltas
        print("\n[6] MULTIPLE CCs WITH DIFFERENT DELTAS")
        print("-" * 70)
        generator_smooth.set_smoothing(
            smoothing_steps=4,
            smoothing_delay=0.03,
            smoothing_value_per_step=15,
        )
        
        logger.info("CC 1: Small change (20→25, delta=5 → 1 step)")
        logger.info("CC 2: Medium change (30→65, delta=35 → 3 steps)")
        logger.info("CC 3: Large change (10→80, delta=70 → 4 steps)")
        
        generator_smooth.send_control_change(control=6, value=20, channel=0)
        generator_smooth.send_control_change(control=7, value=30, channel=0)
        generator_smooth.send_control_change(control=8, value=10, channel=0)
        await asyncio.sleep(0.5)
        
        generator_smooth.send_control_change(control=6, value=25, channel=0)
        generator_smooth.send_control_change(control=7, value=65, channel=0)
        generator_smooth.send_control_change(control=8, value=80, channel=0)
        await asyncio.sleep(1.5)
        
        print("\n" + "="*70)
        print("DEMONSTRATION COMPLETE")
        print("="*70)
        print("\nKey observations:")
        print("- Steps are now DYNAMIC based on value delta")
        print("- Small changes → fewer steps (efficient)")
        print("- Large changes → more steps (smoother)")
        print("- Capped by smoothing_steps to prevent excessive delays")
        print("- Formula: actual_steps = min(max_steps, ceil(delta / value_per_step))")
        print("\nConfiguration tips:")
        print("- smoothing_value_per_step controls resolution:")
        print("  - Higher values = fewer steps for same delta (faster)")
        print("  - Lower values = more steps (smoother)")
        print("- smoothing_steps acts as safety cap for large deltas")
        print("- smoothing_delay sets delay between steps")
        print("="*70 + "\n")
        
    finally:
        generator_sharp.disconnect()
        generator_smooth.disconnect()


if __name__ == "__main__":
    asyncio.run(demo_sharp_vs_smooth())

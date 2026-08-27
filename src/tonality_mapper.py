"""Tonality to color and shape mapping using Circle of Fifths."""

from typing import Dict, Tuple
from src.types import Tonality

# Circle of Fifths arrangement with colors and shapes
# Positions 0-11 arranged around circle (clockwise from C)
TONALITY_MAP: Dict[str, Tonality] = {
    # Major keys
    "C": Tonality("C", (255, 0, 0), "circle", 0),  # Red
    "G": Tonality("G", (255, 127, 0), "pentagon", 1),  # Orange
    "D": Tonality("D", (255, 255, 0), "square", 2),  # Yellow
    "A": Tonality("A", (0, 255, 0), "triangle", 3),  # Green
    "E": Tonality("E", (0, 255, 255), "hexagon", 4),  # Cyan
    "B": Tonality("B", (0, 0, 255), "star", 5),  # Blue
    "F#": Tonality("F#", (127, 0, 255), "diamond", 6),  # Violet
    "C#": Tonality("C#", (255, 0, 255), "octagon", 7),  # Magenta
    "G#": Tonality("G#", (200, 0, 100), "circle", 8),  # Dark Magenta
    "D#": Tonality("D#", (255, 100, 0), "pentagon", 9),  # Dark Orange
    "A#": Tonality("A#", (200, 200, 0), "square", 10),  # Dark Yellow
    "F": Tonality("F", (100, 0, 200), "triangle", 11),  # Indigo
    # Minor keys (add 'm' suffix) - same position, slightly desaturated
    "Cm": Tonality("Cm", (200, 50, 50), "circle", 0),
    "Gm": Tonality("Gm", (200, 127, 50), "pentagon", 1),
    "Dm": Tonality("Dm", (200, 200, 50), "square", 2),
    "Am": Tonality("Am", (50, 200, 50), "triangle", 3),
    "Em": Tonality("Em", (50, 200, 200), "hexagon", 4),
    "Bm": Tonality("Bm", (50, 50, 200), "star", 5),
    "F#m": Tonality("F#m", (127, 50, 200), "diamond", 6),
    "C#m": Tonality("C#m", (200, 50, 200), "octagon", 7),
    "G#m": Tonality("G#m", (150, 50, 100), "circle", 8),
    "D#m": Tonality("D#m", (200, 100, 50), "pentagon", 9),
    "A#m": Tonality("A#m", (150, 150, 50), "square", 10),
    "Fm": Tonality("Fm", (100, 50, 150), "triangle", 11),
}


class TonalityMapper:
    """Maps detected tonalities to colors and shapes on the Circle of Fifths."""

    @staticmethod
    def get_tonality(key_name: str) -> Tonality | None:
        """
        Get tonality information by key name.

        Args:
            key_name: Key name (e.g., "C", "C#m", "F#", "Am")

        Returns:
            Tonality object or None if not found
        """
        if not key_name:
            return None

        # Try exact match first
        if key_name in TONALITY_MAP:
            return TONALITY_MAP[key_name]

        # Try case-insensitive
        normalized = key_name.strip().replace(" ", "")
        for key, tonality in TONALITY_MAP.items():
            if key.lower() == normalized.lower():
                return tonality

        return None

    @staticmethod
    def get_color(key_name: str) -> Tuple[int, int, int] | None:
        """
        Get RGB color for a key.

        Args:
            key_name: Key name

        Returns:
            RGB tuple (0-255, 0-255, 0-255) or None
        """
        tonality = TonalityMapper.get_tonality(key_name)
        return tonality.color if tonality else None

    @staticmethod
    def get_shape(key_name: str) -> str | None:
        """
        Get shape for a key.

        Args:
            key_name: Key name

        Returns:
            Shape name (circle, triangle, square, etc.) or None
        """
        tonality = TonalityMapper.get_tonality(key_name)
        return tonality.shape if tonality else None

    @staticmethod
    def get_wheel_position(key_name: str) -> int | None:
        """
        Get position on circle of fifths (0-11).

        Args:
            key_name: Key name

        Returns:
            Position 0-11 or None
        """
        tonality = TonalityMapper.get_tonality(key_name)
        return tonality.wheel_position if tonality else None

    @staticmethod
    def interpolate_tonality(key1: str, key2: str, factor: float = 0.5) -> Tonality:
        """
        Interpolate between two tonalities (useful for transitions).

        Args:
            key1: First key name
            key2: Second key name
            factor: Interpolation factor (0=key1, 1=key2)

        Returns:
            Interpolated tonality
        """
        tonality1 = TonalityMapper.get_tonality(key1)
        tonality2 = TonalityMapper.get_tonality(key2)

        if not tonality1:
            return tonality2 if tonality2 else Tonality("Unknown", (128, 128, 128), "circle", 0)
        if not tonality2:
            return tonality1

        # Interpolate color
        r = int(tonality1.color[0] * (1 - factor) + tonality2.color[0] * factor)
        g = int(tonality1.color[1] * (1 - factor) + tonality2.color[1] * factor)
        b = int(tonality1.color[2] * (1 - factor) + tonality2.color[2] * factor)

        # For shape, use key1's shape at 0.5 point
        shape = tonality1.shape if factor < 0.5 else tonality2.shape

        # For position, interpolate around the circle
        pos1 = tonality1.wheel_position
        pos2 = tonality2.wheel_position
        # Handle wrap-around on circle
        if abs(pos2 - pos1) > 6:
            if pos2 > pos1:
                pos1 += 12
            else:
                pos2 += 12
        position = int(round(pos1 * (1 - factor) + pos2 * factor)) % 12

        return Tonality(
            f"{key1}-{key2}",
            (r, g, b),
            shape,
            position,
        )

    @staticmethod
    def list_all_tonalities() -> list[Tonality]:
        """Get all available tonalities."""
        return list(TONALITY_MAP.values())

    @staticmethod
    def get_relative_minor(major_key: str) -> str:
        """
        Get relative minor key from major key.

        Args:
            major_key: Major key name (e.g., "C")

        Returns:
            Relative minor key (e.g., "Am")
        """
        minor_map = {
            "C": "Am",
            "G": "Em",
            "D": "Bm",
            "A": "F#m",
            "E": "C#m",
            "B": "G#m",
            "F#": "D#m",
            "C#": "A#m",
            "G#": "D#m",
            "D#": "B#m",
            "A#": "F#m",
            "F": "Dm",
        }
        return minor_map.get(major_key, major_key + "m")

    @staticmethod
    def get_relative_major(minor_key: str) -> str:
        """
        Get relative major key from minor key.

        Args:
            minor_key: Minor key name (e.g., "Am")

        Returns:
            Relative major key (e.g., "C")
        """
        major_map = {
            "Am": "C",
            "Em": "G",
            "Bm": "D",
            "F#m": "A",
            "C#m": "E",
            "G#m": "B",
            "D#m": "F#",
            "A#m": "C#",
            "Dm": "F",
            "Gm": "Bb",
            "Cm": "Eb",
        }
        return major_map.get(minor_key, minor_key.rstrip("m"))

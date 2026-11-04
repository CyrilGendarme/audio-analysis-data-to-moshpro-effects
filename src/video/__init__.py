"""Animated video layer: renders effects on an image or a generated pattern (GPU or CPU)
and streams the result with ffmpeg (SRT/UDP/RTMP/file) for OBS and ffmpeg."""

from .engine import VideoOutput, create_renderer

__all__ = ["VideoOutput", "create_renderer"]

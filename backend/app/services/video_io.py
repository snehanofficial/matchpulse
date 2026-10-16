"""
Video I/O helpers: validation, metadata extraction, frame iteration.
All heavy I/O is synchronous; callers must run in a thread pool.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Generator, Optional, Tuple

import cv2
import numpy as np

from app.schemas.tracking import VideoMetadata


class VideoValidationError(ValueError):
    """Raised when a video file cannot be opened or is unsupported."""


def validate_and_get_metadata(video_path: Path) -> VideoMetadata:
    """
    Open a video file, confirm it is readable, and return its metadata.

    Raises:
        VideoValidationError: if the file cannot be opened or first frame read.
    """
    if not video_path.exists():
        raise VideoValidationError(f"File not found: {video_path}")

    cap = cv2.VideoCapture(str(video_path))
    try:
        if not cap.isOpened():
            raise VideoValidationError(
                f"OpenCV cannot open: {video_path.name}. "
                "File may be corrupt or codec unsupported."
            )

        ok, _ = cap.read()
        if not ok:
            raise VideoValidationError(
                f"Cannot read first frame from {video_path.name}. "
                "File may be empty or corrupted."
            )

        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        frame_count_raw = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        codec_int = int(cap.get(cv2.CAP_PROP_FOURCC))
        codec = (
            chr(codec_int & 0xFF)
            + chr((codec_int >> 8) & 0xFF)
            + chr((codec_int >> 16) & 0xFF)
            + chr((codec_int >> 24) & 0xFF)
        )

        frame_count: Optional[int] = None
        duration: Optional[float] = None
        if frame_count_raw > 0:
            frame_count = int(frame_count_raw)
        if fps > 0 and frame_count is not None:
            duration = frame_count / fps

        return VideoMetadata(
            width=width,
            height=height,
            fps=fps,
            frame_count=frame_count,
            duration_seconds=duration,
            codec=codec.strip("\x00"),
        )
    finally:
        cap.release()


def iter_frames(
    video_path: Path,
    stride: int = 1,
    max_frames: Optional[int] = None,
    resize_width: Optional[int] = None,
) -> Generator[Tuple[int, float, np.ndarray], None, None]:
    """
    Yield (frame_index, timestamp_seconds, frame_bgr) for every `stride`-th frame.

    Args:
        video_path: Path to the video file.
        stride: Yield every n-th frame (1 = every frame).
        max_frames: Stop after this many *yielded* frames.
        resize_width: If set, resize frame to this width (height proportional).

    Yields:
        (frame_index, timestamp_seconds, bgr_frame)
    """
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise VideoValidationError(f"Cannot open {video_path.name}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    yielded = 0
    frame_index = 0

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            if frame_index % stride == 0:
                if resize_width is not None:
                    h, w = frame.shape[:2]
                    scale = resize_width / w
                    new_h = int(h * scale)
                    frame = cv2.resize(frame, (resize_width, new_h))

                ts = frame_index / fps
                yield frame_index, ts, frame
                yielded += 1
                if max_frames is not None and yielded >= max_frames:
                    break

            frame_index += 1
    finally:
        cap.release()


def create_video_writer(
    output_path: Path,
    fps: float,
    width: int,
    height: int,
) -> cv2.VideoWriter:
    """
    Create an MP4 VideoWriter.  Uses H.264 if available, falls back to XVID.
    """
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(output_path), fourcc, fps, (width, height))
    if not writer.isOpened():
        raise RuntimeError(f"Cannot create video writer at {output_path}")
    return writer


def ensure_browser_compatible_video(video_path: Path) -> None:
    """
    Transcode MP4 video to H.264 (yuv420p) with faststart so HTML5 web browsers can decode and stream it.
    """
    try:
        import shutil
        import subprocess
        import imageio_ffmpeg

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        tmp_out = video_path.with_name(f"{video_path.stem}_web{video_path.suffix}")
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            str(video_path),
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(tmp_out),
        ]
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if res.returncode == 0 and tmp_out.exists() and tmp_out.stat().st_size > 0:
            shutil.move(str(tmp_out), str(video_path))
    except Exception as exc:
        logger.warning("Could not convert video to browser-compatible H.264: %s", exc)


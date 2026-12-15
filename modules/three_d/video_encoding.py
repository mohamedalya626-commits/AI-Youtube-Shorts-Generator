"""FFmpeg command construction for Blender-rendered PNG sequences."""

def build_ffmpeg_command(ffmpeg, fps, start_number, input_pattern, output_path):
    """Encode PNG frames to H.264 while padding odd dimensions by one pixel.

    Padding preserves every rendered pixel and avoids H.264/yuv420p's
    requirement that both output dimensions be divisible by two.
    """
    return [
        str(ffmpeg), "-y",
        "-framerate", str(int(fps)),
        "-start_number", str(int(start_number)),
        "-i", str(input_pattern),
        "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(output_path),
    ]

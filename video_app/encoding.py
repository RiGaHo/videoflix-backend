"""FFmpeg encoding into the three required HLS resolutions."""

import subprocess

RESOLUTIONS = {"480p": 480, "720p": 720, "1080p": 1080}


def run_ffmpeg(arguments):
    """Surface FFmpeg diagnostics to the background job's error handler."""
    subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
        + arguments, check=True, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )


def encode_resolution(source, directory, height):
    """Encode H.264/AAC with optional audio and six-second keyframes."""
    directory.mkdir()
    run_ffmpeg([
        "-i", str(source), "-map", "0:v:0", "-map", "0:a:0?",
        "-vf", f"scale=trunc(oh*dar/2)*2:{height},setsar=1",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-pix_fmt", "yuv420p", "-force_key_frames", "expr:gte(t,n_forced*6)",
        "-c:a", "aac", "-b:a", "128k", "-f", "hls", "-hls_time", "6",
        "-hls_playlist_type", "vod", "-hls_flags", "independent_segments",
        "-hls_segment_filename", str(directory / "%03d.ts"),
        str(directory / "index.m3u8"),
    ])
    rewrite_segment_urls(directory / "index.m3u8")


def rewrite_segment_urls(playlist):
    """Match the documented trailing slash on the segment endpoint."""
    lines = playlist.read_text().splitlines()
    rewritten = [line if line.startswith("#") or not line else line + "/"
                 for line in lines]
    playlist.write_text("\n".join(rewritten) + "\n")


def encode_video(source, directory):
    """Generate all variants and a thumbnail inside the staging directory."""
    for resolution, height in RESOLUTIONS.items():
        encode_resolution(source, directory / resolution, height)
    run_ffmpeg([
        "-i", str(source), "-frames:v", "1", "-vf", "scale=640:-2",
        str(directory / "thumbnail.jpg"),
    ])

import os
import random
import ffmpeg
from PIL import Image, ImageDraw, ImageFont

class Composer:
    def __init__(self, job_id=None):
        self.job_id = job_id or __import__('uuid').uuid4().hex
        self.temp_dir = os.path.join(os.getcwd(), "assets", "work", "jobs", self.job_id, "temp")
        self.final_dir = os.path.join(os.getcwd(), "assets", "final")
        self.avatar_path = os.path.join(os.getcwd(), "assets", "avatar", "avatars.mp4")
        
        os.makedirs(self.temp_dir, exist_ok=True)
        os.makedirs(self.final_dir, exist_ok=True)
        self.transitions = ['fade', 'diagbr', 'diagtl']

    def get_duration(self, filepath):
        try:
            probe = ffmpeg.probe(filepath)
            return float(probe['format']['duration'])
        except:
            return 0.0

    @staticmethod
    @staticmethod
    def _normalize_final_audio(audio_stream):
        """Apply loudness normalization and a true-peak safety limiter before AAC."""
        target_lufs = float(os.getenv("AUDIO_TARGET_LUFS", "-14"))
        true_peak = float(os.getenv("AUDIO_TRUE_PEAK", "-1.5"))
        limiter_level = float(os.getenv("AUDIO_LIMITER_LEVEL", "0.82"))
        if not 0.1 <= limiter_level <= 1.0:
            raise ValueError("AUDIO_LIMITER_LEVEL must be between 0.1 and 1.0.")
        normalized = ffmpeg.filter(
            audio_stream, "loudnorm", I=target_lufs, TP=true_peak, LRA=11
        )
        return ffmpeg.filter(
            normalized, "alimiter", limit=limiter_level,
            attack=5, release=50, level=0
        )

    def _resolve_subtitle_font():
        """Choose an Arabic-capable font; Pillow RAQM handles shaping and bidi."""
        configured = os.getenv("SUBTITLE_FONT")
        candidates = [
            configured,
            "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
            "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
            "/usr/share/fonts/opentype/fonts-hosny-amiri/Amiri-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
        for path in candidates:
            if path and os.path.isfile(path):
                return path
        raise RuntimeError(
            "No Arabic-capable subtitle font found. Install fonts-noto-core "
            "or set SUBTITLE_FONT to an Arabic font file."
        )

    @staticmethod
    def _shape_caption_line(line):
        """Keep logical Unicode order; RAQM performs Arabic shaping and bidi."""
        return str(line)

    @staticmethod
    def _caption_width(draw, text, font):
        box = draw.textbbox((0, 0), text, font=font, direction="rtl", language="ar")
        return box[2] - box[0]

    def _render_caption_image(self, scene):
        """Render legible RTL captions with measured wrapping and RAQM."""
        from PIL import features

        caption = str(scene.get("text", "")).strip()
        if not caption:
            return None
        if not features.check("raqm"):
            raise RuntimeError(
                "Pillow lacks libraqm; Arabic caption shaping is unavailable. "
                "Install a Pillow build with RAQM support."
            )

        font_path = self._resolve_subtitle_font()
        canvas = Image.new("RGBA", (1080, 500), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas)
        max_text_width = 940
        chosen = None

        for font_size in (50, 46, 42, 38, 34, 30):
            font = ImageFont.truetype(font_path, font_size, layout_engine=ImageFont.Layout.RAQM)
            lines, current = [], ""
            for word in caption.split():
                candidate = f"{current} {word}".strip()
                if current and self._caption_width(draw, candidate, font) > max_text_width:
                    lines.append(current)
                    current = word
                else:
                    current = candidate
            if current:
                lines.append(current)

            metrics = [
                draw.textbbox((0, 0), line, font=font, direction="rtl", language="ar")
                for line in lines
            ]
            heights = [max(1, box[3] - box[1]) for box in metrics]
            text_height = sum(heights) + 10 * max(0, len(lines) - 1)
            if text_height <= 420 and all(self._caption_width(draw, line, font) <= max_text_width for line in lines):
                chosen = (font, lines, metrics, heights, text_height)
                break

        if chosen is None:
            raise RuntimeError("Arabic caption could not fit into the safe subtitle area.")

        font, lines, metrics, heights, text_height = chosen
        box_width = min(1020, max(self._caption_width(draw, line, font) for line in lines) + 64)
        box_height = min(470, text_height + 48)
        box_x = (1080 - box_width) // 2
        box_y = (500 - box_height) // 2
        draw.rounded_rectangle(
            (box_x, box_y, box_x + box_width, box_y + box_height),
            radius=22,
            fill=(0, 0, 0, 188),
            outline=(255, 255, 255, 55),
            width=2,
        )

        y = box_y + (box_height - text_height) // 2
        for line, bbox, height in zip(lines, metrics, heights):
            line_width = bbox[2] - bbox[0]
            x = (1080 - line_width) // 2
            draw.text(
                (x, y - bbox[1]),
                line,
                font=font,
                fill=(255, 255, 255, 255),
                stroke_width=1,
                stroke_fill=(0, 0, 0, 220),
                direction="rtl",
                language="ar",
            )
            y += height + 10

        image_path = os.path.join(self.temp_dir, f"caption_{scene.get('id', 'scene')}.png")
        canvas.save(image_path, format="PNG", optimize=True)
        return image_path

    def _subtitle_filter(self, video_stream, scene):
        """Overlay a pre-shaped transparent PNG caption onto the video."""
        image_path = self._render_caption_image(scene)
        if not image_path:
            return video_stream
        duration = max(0.5, float(scene.get("duration", 6)) + 1.0)
        caption_stream = ffmpeg.input(
            image_path, loop=1, framerate=30, t=duration
        ).video
        return ffmpeg.overlay(
            video_stream,
            caption_stream,
            x=0,
            y="H-h-150",
            eof_action="repeat",
            shortest=1,
        )

    def process_scene(self, scene, video_pair, is_avatar=False):
        """
        Combines Audio with Visuals.
        - If Avatar: Loop single video + CROP LOGO.
        - If Stock: Split duration 50/50 between Video A and Video B.
        """
        scene_id = scene['id']
        audio_path = scene['audio_path']
        total_duration = scene['duration']
        output_path = os.path.join(self.temp_dir, f"scene_{scene_id}.mp4")

        try:
            input_audio = ffmpeg.input(audio_path)

            if is_avatar:
                # --- AVATAR MODE (Single Loop + CROP) ---
                print(f"   ⚙️ Processing Scene {scene_id}: 🤖 Avatar Mode (Cropped)")
                
                video_stream = (
                    ffmpeg.input(video_pair[0], stream_loop=-1)
                    .trim(duration=total_duration + 0.5)
                    .setpts('PTS-STARTPTS')
                    
                    # ---------------------------------------------------------
                    # ✂️ LOGO REMOVAL CROP
                    # ---------------------------------------------------------
                    # Current setting: Removes 150px from BOTTOM.
                    .filter('crop', 'iw', 'ih-150', 0, 0) 
                    
                    # ---------------------------------------------------------
                    # 📏 RESIZE & CENTER
                    # ---------------------------------------------------------
                    .filter('scale', 1080, 1920, force_original_aspect_ratio='increase')
                    .filter('crop', 1080, 1920)
                    .filter('fps', fps=30, round='up')
                    .filter('setsar', 1)
                )
            else:
                # --- DUAL VIDEO MODE (50/50 Split) ---
                print(f"   ⚙️ Processing Scene {scene_id}: 🎞️ A/B Split Mode")
                path_a, path_b = video_pair
                
                duration_a = total_duration / 2
                duration_b = (total_duration / 2) + 0.5 

                # force_original_aspect_ratio='increase' fills the 9:16 frame and
                # lets the crop trim the overflow; a bare scale would squash any
                # clip Wikimedia stills or other source clips return in a different aspect ratio.
                stream_a = (
                    ffmpeg.input(path_a, stream_loop=-1)
                    .trim(duration=duration_a)
                    .setpts('PTS-STARTPTS')
                    .filter('scale', 1080, 1920, force_original_aspect_ratio='increase')
                    .filter('crop', 1080, 1920)
                    .filter('fps', fps=30, round='up')
                    .filter('setsar', 1)
                )

                stream_b = (
                    ffmpeg.input(path_b, stream_loop=-1)
                    .trim(duration=duration_b)
                    .setpts('PTS-STARTPTS')
                    .filter('scale', 1080, 1920, force_original_aspect_ratio='increase')
                    .filter('crop', 1080, 1920)
                    .filter('fps', fps=30, round='up')
                    .filter('setsar', 1)
                )

                video_stream = ffmpeg.concat(stream_a, stream_b, v=1, a=0)

            # Burn Arabic captions into the picture before encoding.
            video_stream = self._subtitle_filter(video_stream, scene)

            # Combine Video + Audio
            runner = ffmpeg.output(
                video_stream, 
                input_audio, 
                output_path, 
                vcodec='libx264', 
                acodec='aac', 
                ar=48000,
                pix_fmt='yuv420p',
                shortest=None
            )
            
            runner.run(overwrite_output=True, quiet=True)
            return output_path

        except ffmpeg.Error as e:
            print(f"❌ Render Fail Scene {scene_id}: {e.stderr.decode('utf8') if e.stderr else str(e)}")
            return None

    def render_all_scenes(self, script_data, video_pairs):
        """
        Iterates script, handles Avatar injection logic (TWICE), and renders individual scenes.
        """
        rendered_paths = []
        
        # 1. Randomly pick TWO distinct middle scenes for the Avatar
        # We pick from range [1, len-2] to avoid the Hook (0) and Outro (last)
        avatar_indices = []
        
        # Only inject if we have enough scenes (need at least 4 scenes to safely pick 2 middle ones)
        # Documentary footage must not receive a random generic avatar: it can
        # contradict the narration (e.g. a modern woman in a Pompeii short).
        # Avatar injection is now an explicit opt-in for formats that need it.
        if (
            os.getenv("ENABLE_AVATAR", "0").strip().lower() in {"1", "true", "yes"}
            and len(script_data) >= 4
            and os.path.exists(self.avatar_path)
        ):
            valid_range = list(range(1, len(script_data) - 1)) # All valid middle indices
            
            # Pick 2 unique indices if possible, otherwise just 1
            count_to_pick = 2 if len(valid_range) >= 2 else 1
            avatar_indices = random.sample(valid_range, count_to_pick)
            
            # Sort them just for cleaner logging
            avatar_indices.sort()
            human_readable_indices = [i + 1 for i in avatar_indices]
            print(f"🎲 Avatar set for Scenes: {human_readable_indices}")

        # 2. Render Loop
        for i, scene in enumerate(script_data):
            current_pair = video_pairs[i] if i < len(video_pairs) else None
            is_avatar = False

            # Injection Logic: Check if current index is in our chosen list
            if i in avatar_indices:
                current_pair = (self.avatar_path, None)
                is_avatar = True
            elif current_pair is None:
                print(f"❌ Missing visual assets for scene {scene.get('id', i + 1)}.")
                return []

            output_path = self.process_scene(scene, current_pair, is_avatar)
            if not output_path:
                print(f"❌ Scene {scene.get('id', i + 1)} failed to render.")
                return []
            rendered_paths.append(output_path)
        
        return rendered_paths if len(rendered_paths) == len(script_data) else []

    def concatenate_with_transitions(self, video_paths, output_filename="final_short.mp4"):
        """
        Stitches rendered scenes together.
        INCLUDES FIXES FOR: Windows 0x80004005 Error & Playback Issues.
        """
        print("🎬 Stitching final video...")
        output_path = os.path.join(self.final_dir, output_filename)
        
        if os.path.exists(output_path):
            try:
                os.remove(output_path)
            except:
                print("⚠️ Warning: Could not delete old file. It might be open in a player.")

        if not video_paths:
            return None

        input1 = ffmpeg.input(video_paths[0])
        v_stream = input1.video
        a_stream = input1.audio
        
        current_dur = self.get_duration(video_paths[0])

        for i in range(1, len(video_paths)):
            next_clip = ffmpeg.input(video_paths[i])
            next_dur = self.get_duration(video_paths[i])
            
            trans_dur = 0.5
            offset = current_dur - trans_dur
            
            effect = random.choice(self.transitions)
            print(f"   ✨ Transition {i}: '{effect}' at {offset:.2f}s")

            v_stream = ffmpeg.filter(
                [v_stream, next_clip.video], 
                'xfade', 
                transition=effect, 
                duration=trans_dur, 
                offset=offset
            )
            
            a_stream = ffmpeg.filter(
                [a_stream, next_clip.audio], 
                'acrossfade', 
                d=trans_dur
            )
            
            current_dur = (current_dur + next_dur) - trans_dur

        # Optional locally licensed music bed. Voice stays primary and the
        # music is ducked automatically while narration is active.
        music_path = os.getenv("BACKGROUND_MUSIC_FILE", "").strip()
        if music_path and os.path.isfile(music_path):
            music_gain = float(os.getenv("BACKGROUND_MUSIC_GAIN", "0.12"))
            music_stream = ffmpeg.input(music_path, stream_loop=-1).audio
            music_stream = ffmpeg.filter(music_stream, "atrim", duration=current_dur)
            music_stream = ffmpeg.filter(music_stream, "volume", music_gain)
            music_stream = ffmpeg.filter(music_stream, "afade", t="in", st=0, d=1)
            music_stream = ffmpeg.filter(
                music_stream, "afade", t="out",
                st=max(0.0, current_dur - 2.0), d=min(2.0, current_dur)
            )
            ducked_music = ffmpeg.filter(
                [music_stream, a_stream], "sidechaincompress",
                threshold=0.03, ratio=8, attack=20, release=600
            )
            a_stream = ffmpeg.filter(
                [a_stream, ducked_music], "amix",
                inputs=2, duration="first", dropout_transition=2
            )
            print("🎵 Added local background music with voice ducking.")

        # Normalize final narration, then leave headroom for AAC true-peak overshoot.
        a_stream = self._normalize_final_audio(a_stream)

        try:
            runner = ffmpeg.output(
                v_stream, 
                a_stream, 
                output_path, 
                vcodec='libx264',   # Standard H.264 video
                acodec='aac',       # Standard AAC audio
                ar=48000,           # Standard delivery sample rate
                pix_fmt='yuv420p',  # 🔥 FIX 1: Windows compatibility
                movflags='faststart', # 🔥 FIX 2: Corruption fix
                preset='medium' 
            )
            
            runner.run(overwrite_output=True, quiet=False)
            
            print(f"✅ FINAL VIDEO SAVED: {output_path}")
            return output_path

        except ffmpeg.Error as e:
            error_log = e.stderr.decode('utf8') if e.stderr else str(e)
            print(f"❌ Stitching Error: {error_log}")
            return None
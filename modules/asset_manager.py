"""Free, keyless stock-image sourcing from Wikimedia Commons.

Each still is rendered into a short vertical MP4 with a subtle Ken Burns move,
so the existing A/B scene composer can keep working without Pexels credentials.
"""
import html
import os
import re
import uuid
from urllib.parse import quote

import ffmpeg
import requests
from dotenv import load_dotenv


class AssetManager:
    API_URL = "https://commons.wikimedia.org/w/api.php"
    USER_AGENT = (
        "AutoShortsAI/1.0 "
        "(https://github.com/mohamedalya626-commits/AI-Youtube-Shorts-Generator)"
    )
    MIME_EXTENSIONS = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
    }

    def __init__(self, job_id=None):
        load_dotenv()
        self.job_id = job_id or uuid.uuid4().hex
        self.assets_dir = os.path.join(
            os.getcwd(), "assets", "work", "jobs", self.job_id, "video"
        )
        self.attribution_dir = os.path.join(
            os.getcwd(), "assets", "final", "attributions"
        )
        os.makedirs(self.assets_dir, exist_ok=True)
        os.makedirs(self.attribution_dir, exist_ok=True)
        self.attribution_path = os.path.join(
            self.attribution_dir, f"{self.job_id}.txt"
        )
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": self.USER_AGENT})
        self._attributions = []

    @staticmethod
    def _clean_query(query):
        query = re.sub(r"[^a-zA-Z0-9 -]", " ", str(query or ""))
        query = re.sub(r"\s+", " ", query).strip()
        return query[:120] or "historical archive"

    @staticmethod
    def _metadata_value(metadata, key, default="Not provided"):
        value = metadata.get(key, {}).get("value", default)
        value = re.sub(r"<[^>]+>", " ", str(value))
        return html.unescape(re.sub(r"\s+", " ", value)).strip() or default

    @staticmethod
    def _candidate_score(query, page, metadata):
        """Score only literal subject evidence in Commons metadata."""
        stopwords = {
            "the", "and", "for", "with", "from", "into", "over", "under",
            "photo", "image", "picture", "view", "historic", "historical",
            "old", "new", "ancient", "modern", "aerial", "drone", "close",
            "wide", "shot", "at", "sea", "of", "in", "on", "by"
        }
        tokens = [
            token for token in re.findall(r"[a-z0-9]+", str(query or "").lower())
            if len(token) > 2 and token not in stopwords
        ]
        title = str(page.get("title", "")).lower()
        description = AssetManager._metadata_value(metadata, "ImageDescription", "")
        object_name = AssetManager._metadata_value(metadata, "ObjectName", "")
        categories = AssetManager._metadata_value(metadata, "Categories", "")
        searchable = f"{title} {description} {object_name} {categories}".lower()
        title_tokens = set(re.findall(r"[a-z0-9]+", title))
        searchable_tokens = set(re.findall(r"[a-z0-9]+", searchable))
        matched = set(tokens) & searchable_tokens
        title_matches = set(tokens) & title_tokens
        # Strongly reward the actual named subject in the file title.
        return len(matched) * 3 + len(title_matches) * 4

    @staticmethod
    def _is_relevant_candidate(query, page, metadata):
        """Reject mood-only/category-only matches instead of filling with junk."""
        stopwords = {
            "the", "and", "for", "with", "from", "into", "over", "under",
            "photo", "image", "picture", "view", "historic", "historical",
            "old", "new", "ancient", "modern", "aerial", "drone", "close",
            "wide", "shot", "at", "sea", "of", "in", "on", "by"
        }
        tokens = {
            token for token in re.findall(r"[a-z0-9]+", str(query or "").lower())
            if len(token) > 2 and token not in stopwords
        }
        title = str(page.get("title", "")).lower()
        description = AssetManager._metadata_value(metadata, "ImageDescription", "")
        object_name = AssetManager._metadata_value(metadata, "ObjectName", "")
        categories = AssetManager._metadata_value(metadata, "Categories", "")
        searchable = f"{title} {description} {object_name} {categories}".lower()
        matched = tokens & set(re.findall(r"[a-z0-9]+", searchable))
        title_matched = tokens & set(re.findall(r"[a-z0-9]+", title))
        # At least two subject terms, with one appearing in the title.
        # A single highly specific named subject is also acceptable.
        return (len(matched) >= 2 and bool(title_matched)) or (
            len(tokens) == 1 and len(title_matched) == 1
        )

    def search_image(self, query):
        """Return only a subject-matched Commons image with a usable license."""
        clean_query = self._clean_query(query)
        print(f"   🔎 Searching Wikimedia Commons for exact subject: '{clean_query}'...")
        params = {
            "action": "query",
            "format": "json",
            "formatversion": 2,
            "generator": "search",
            "gsrnamespace": 6,
            "gsrlimit": 30,
            "gsrsearch": f'filetype:bitmap "{clean_query}"',
            "prop": "imageinfo",
            "iiprop": "url|mime|extmetadata",
            "iiurlwidth": 1600,
        }
        try:
            response = self.session.get(self.API_URL, params=params, timeout=25)
            response.raise_for_status()
            pages = response.json().get("query", {}).get("pages", [])
        except (requests.RequestException, ValueError) as error:
            print(f"      ⚠️ Wikimedia search failed: {error}")
            return None

        candidates = []
        for page in pages:
            image_info = (page.get("imageinfo") or [{}])[0]
            mime = image_info.get("mime", "")
            metadata = image_info.get("extmetadata", {})
            license_name = self._metadata_value(metadata, "LicenseShortName", "")
            thumbnail = image_info.get("thumburl") or image_info.get("url")
            if mime not in self.MIME_EXTENSIONS or not thumbnail or not license_name:
                continue
            if not self._is_relevant_candidate(clean_query, page, metadata):
                print(f"      🚫 Rejected weak visual match: {page.get('title', 'Untitled file')}")
                continue
            candidates.append({
                "title": page.get("title", "Untitled file"),
                "url": thumbnail,
                "mime": mime,
                "metadata": metadata,
                "license": license_name,
                "page_url": "https://commons.wikimedia.org/wiki/"
                            + quote(page.get("title", "").replace(" ", "_"), safe=":/"),
                "_relevance": self._candidate_score(clean_query, page, metadata),
            })

        if not candidates:
            print(f"      ❌ No sufficiently relevant licensed image found for: {clean_query}")
            return None

        candidates.sort(key=lambda item: item["_relevance"], reverse=True)
        selected = candidates[0]
        selected.pop("_relevance", None)
        print(f"      🎯 Selected subject-matched image: {selected['title']}")
        return selected

    def download_image(self, record, filename):
        extension = self.MIME_EXTENSIONS[record["mime"]]
        save_path = os.path.join(self.assets_dir, filename + extension)
        if os.path.isfile(save_path) and os.path.getsize(save_path) > 0:
            return save_path

        temp_path = save_path + ".part"
        try:
            with self.session.get(record["url"], stream=True, timeout=45) as response:
                response.raise_for_status()
                with open(temp_path, "wb") as output:
                    for chunk in response.iter_content(chunk_size=64 * 1024):
                        if chunk:
                            output.write(chunk)
            if not os.path.isfile(temp_path) or os.path.getsize(temp_path) < 1024:
                raise RuntimeError("Image download was empty or unexpectedly small")
            os.replace(temp_path, save_path)
            return save_path
        except Exception as error:
            if os.path.exists(temp_path):
                os.remove(temp_path)
            print(f"      ❌ Image download failed: {error}")
            return None

    def render_image_clip(self, image_path, filename, duration=6):
        """Turn one still into a 9:16 H.264 clip with a gentle zoom."""
        output_path = os.path.join(self.assets_dir, filename)
        if os.path.isfile(output_path) and os.path.getsize(output_path) > 0:
            return output_path

        try:
            frames = max(90, int(duration * 30))
            video = (
                ffmpeg.input(image_path)
                .filter(
                    "scale", 1080, 1920,
                    force_original_aspect_ratio="increase"
                )
                .filter("crop", 1080, 1920)
                .filter(
                    "zoompan",
                    z="min(zoom+0.00035,1.06)",
                    x="iw/2-(iw/zoom/2)",
                    y="ih/2-(ih/zoom/2)",
                    d=frames,
                    s="1080x1920",
                    fps=30,
                )
            )
            (
                ffmpeg.output(
                    video,
                    output_path,
                    vcodec="libx264",
                    pix_fmt="yuv420p",
                    r=30,
                    t=duration,
                    movflags="+faststart",
                )
                .overwrite_output()
                .run(quiet=True)
            )
            if not os.path.isfile(output_path) or os.path.getsize(output_path) == 0:
                raise RuntimeError("FFmpeg did not create a non-empty video")
            return output_path
        except ffmpeg.Error as error:
            details = error.stderr.decode("utf-8", errors="replace") if error.stderr else str(error)
            print(f"      ❌ Still-image render failed: {details[-1200:]}")
            return None

    def _record_attribution(self, record):
        metadata = record["metadata"]
        author = self._metadata_value(metadata, "Artist")
        credit = self._metadata_value(metadata, "Credit")
        license_url = self._metadata_value(metadata, "LicenseUrl", "See source page")
        line = (
            f"Title: {record['title']}\n"
            f"Author: {author}\n"
            f"Credit: {credit}\n"
            f"License: {record['license']} ({license_url})\n"
            f"Source: {record['page_url']}\n"
        )
        if line not in self._attributions:
            self._attributions.append(line)

    def _save_attributions(self):
        if not self._attributions:
            return
        with open(self.attribution_path, "w", encoding="utf-8") as output:
            output.write(
                "Media attribution for this generated video. Preserve these credits "
                "when publishing or redistributing the video.\n\n"
            )
            output.write("\n".join(self._attributions))

    def get_videos(self, script_data):
        """Return two generated MP4 clips per scene, matching Composer's interface."""
        print("🎞️ Building scene clips from Wikimedia Commons (no API key required)...")
        video_pairs = []

        for scene in script_data:
            scene_id = scene["id"]
            query_a = scene.get("visual_1", scene.get("keywords", "historical archive"))
            query_b = scene.get("visual_2", query_a)
            paths = []

            for suffix, query in (("a", query_a), ("b", query_b)):
                record = self.search_image(query)
                if not record:
                    paths.append(None)
                    continue
                image_path = self.download_image(record, f"scene_{scene_id}_{suffix}")
                clip_path = (
                    self.render_image_clip(image_path, f"scene_{scene_id}_{suffix}.mp4")
                    if image_path else None
                )
                if clip_path:
                    self._record_attribution(record)
                paths.append(clip_path)

            path_a, path_b = paths
            # Do not duplicate one still to disguise a missing second visual.
            if path_a and path_b and os.path.realpath(path_a) != os.path.realpath(path_b):
                video_pairs.append((path_a, path_b))
                print(f"   ✅ Scene {scene_id} ready.")
            else:
                video_pairs.append(None)
                print(f"   ❌ Scene {scene_id} has no usable Commons image.")

        self._save_attributions()
        if self._attributions:
            print(f"🧾 Media credits saved to: {self.attribution_path}")
        return video_pairs


if __name__ == "__main__":
    manager = AssetManager()
    demo = [{
        "id": 1,
        "visual_1": "Mary Celeste ship",
        "visual_2": "Atlantic ocean sailing ship",
    }]
    print(manager.get_videos(demo))

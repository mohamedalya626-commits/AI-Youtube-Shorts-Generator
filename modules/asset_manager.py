import json
import os
import random
import re
import subprocess
import uuid

import requests
from dotenv import load_dotenv

load_dotenv()


class AssetManager:
    """
    Fetches freely reusable still images from Wikimedia Commons and turns
    them into subtle-motion 9:16 clips. No Pexels account or API key needed.
    Every downloaded asset gets a machine-readable attribution sidecar.
    """

    API_URL = "https://commons.wikimedia.org/w/api.php"
    USER_AGENT = "AutoShortsAI/1.0 (YouTube Shorts educational video generator)"
    ALLOWED_LICENSE_MARKERS = (
        "public domain", "cc0", "cc by", "cc-by", "cc by-sa", "cc-by-sa",
        "creative commons attribution", "creative commons zero",
    )

    def __init__(self, job_id=None):
        self.job_id = job_id or uuid.uuid4().hex
        self.assets_dir = os.path.join(
            os.getcwd(), "assets", "work", "jobs", self.job_id, "video"
        )
        os.makedirs(self.assets_dir, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": self.USER_AGENT})
        self.seen_pages = set()

    @classmethod
    def _license_is_reusable(cls, license_name):
        value = (license_name or "").strip().lower()
        if not value:
            return False
        if any(term in value for term in ("noncommercial", "non-commercial", "no derivatives", "no-derivatives")) or re.search(r"\\b(?:nc|nd)\\b", value):
            return False
        return any(marker in value for marker in cls.ALLOWED_LICENSE_MARKERS)

    @staticmethod
    def _metadata_value(extmetadata, key):
        item = extmetadata.get(key) or {}
        value = item.get("value", "") if isinstance(item, dict) else str(item)
        return re.sub(r"<[^>]+>", " ", str(value)).strip()

    def search_image(self, query):
        """Return one Commons image with a reusable license and attribution."""
        terms = [query, " ".join(query.split()[-2:])]
        for term in dict.fromkeys(t for t in terms if t):
            try:
                response = self.session.get(
                    self.API_URL,
                    params={
                        "action": "query",
                        "format": "json",
                        "list": "search",
                        "srnamespace": 6,
                        "srsearch": term,
                        "srlimit": 12,
                    },
                    timeout=20,
                )
                response.raise_for_status()
                pages = response.json().get("query", {}).get("search", [])
                titles = [p["title"] for p in pages if p.get("title")]
                if not titles:
                    continue

                info = self.session.get(
                    self.API_URL,
                    params={
                        "action": "query",
                        "format": "json",
                        "titles": "|".join(titles),
                        "prop": "imageinfo",
                        "iiprop": "url|extmetadata",
                        "iiurlwidth": 1920,
                    },
                    timeout=20,
                )
                info.raise_for_status()
                page_map = info.json().get("query", {}).get("pages", {})
                candidates = []
                for page in page_map.values():
                    image = (page.get("imageinfo") or [{}])[0]
                    mime = image.get("mime", "")
                    if not mime.startswith("image/") or mime in ("image/svg+xml", "image/gif"):
                        continue
                    ext = image.get("extmetadata", {})
                    license_name = self._metadata_value(ext, "LicenseShortName")
                    if not self._license_is_reusable(license_name):
                        continue
                    page_url = page.get("canonicalurl") or (
                        "https://commons.wikimedia.org/wiki/" + page.get("title", "").replace(" ", "_")
                    )
                    if page_url in self.seen_pages:
                        continue
                    candidates.append({
                        "title": page.get("title", ""),
                        "url": image.get("thumburl") or image.get("url"),
                        "page_url": page_url,
                        "license": license_name,
                        "license_url": self._metadata_value(ext, "LicenseUrl"),
                        "artist": self._metadata_value(ext, "Artist") or "Author not stated",
                        "credit": self._metadata_value(ext, "Credit"),
                    })
                if candidates:
                    selected = random.choice(candidates)
                    self.seen_pages.add(selected["page_url"])
                    return selected
            except Exception as exc:
                print(f"   ⚠️ Wikimedia Commons search failed for '{term}': {exc}")
        return None

    def _download_and_animate(self, media, filename):
        image_path = os.path.join(self.assets_dir, filename.rsplit(".", 1)[0] + ".jpg")
        video_path = os.path.join(self.assets_dir, filename)
        temp_image = image_path + ".part"
        try:
            with self.session.get(media["url"], stream=True, timeout=40) as response:
                response.raise_for_status()
                with open(temp_image, "wb") as target:
                    for chunk in response.iter_content(chunk_size=1024 * 64):
                        if chunk:
                            target.write(chunk)
            if not os.path.exists(temp_image) or os.path.getsize(temp_image) < 1024:
                raise RuntimeError("Commons image download was empty or incomplete")
            os.replace(temp_image, image_path)

            # Gentle Ken Burns movement turns a still into a usable scene clip.
            vf = (
                "scale=1200:2134:force_original_aspect_ratio=increase,"
                "crop=1200:2134,"
                "zoompan=z='min(zoom+0.0008,1.08)':d=90:"
                "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                "s=1080x1920:fps=30"
            )
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loop", "1", "-i", image_path,
                    "-vf", vf, "-t", "3", "-an",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", video_path,
                ],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            )
            if not os.path.exists(video_path) or os.path.getsize(video_path) == 0:
                raise RuntimeError("FFmpeg did not create a video clip")

            with open(video_path + ".attribution.json", "w", encoding="utf-8") as handle:
                json.dump(media, handle, ensure_ascii=False, indent=2)
            return video_path
        except Exception as exc:
            for path in (temp_image, video_path):
                try:
                    if os.path.exists(path):
                        os.remove(path)
                except OSError:
                    pass
            print(f"      ❌ Could not prepare Commons media {filename}: {exc}")
            return None

    def get_videos(self, script_data):
        """
        Returns two animated image clips per scene, in the same tuple format
        expected by Composer. Missing assets are reported so main.py can fail
        safely rather than silently rendering an incomplete video.
        """
        print("🎥 Finding freely licensed Wikimedia Commons visuals...")
        pairs = []
        for scene in script_data:
            scene_id = scene["id"]
            query_a = scene.get("visual_1", scene.get("keywords", "historical archive"))
            query_b = scene.get("visual_2", query_a)
            paths = []
            for suffix, query in (("a", query_a), ("b", query_b)):
                media = self.search_image(query)
                path = self._download_and_animate(media, f"scene_{scene_id}_{suffix}.mp4") if media else None
                paths.append(path)
            path_a, path_b = paths
            if not path_a and path_b:
                path_a = path_b
            if not path_b and path_a:
                path_b = path_a
            if path_a and path_b:
                print(f"   ✅ Scene {scene_id} visuals ready.")
                pairs.append((path_a, path_b))
            else:
                print(f"   ❌ Scene {scene_id}: no usable Commons visuals found.")
                pairs.append(None)
        return pairs

"""Free, keyless stock-image sourcing from Wikimedia Commons.

Each still is rendered into a short vertical MP4 with a subtle Ken Burns move,
so the existing A/B scene composer can keep working without Pexels credentials.
"""
import html
import json
import math
import os
import random
import re
import uuid
from datetime import datetime, timezone
from urllib.parse import quote

import ffmpeg
import requests
from PIL import Image, ImageDraw

from modules.providers.comfyui import ComfyUIClient, ComfyUIError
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
        self.provenance_path = os.path.join(
            self.attribution_dir, f"{self.job_id}.generation.json"
        )
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": self.USER_AGENT})
        self.comfyui = ComfyUIClient()
        self._attributions = []
        self._generation_provenance = []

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
            "photo", "image", "picture", "view",
            "old", "new", "aerial", "drone", "close",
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

        query_lower = str(query or "").lower()
        # Named historical subjects are hard anchors, not optional keywords.
        if "mary celeste" in query_lower and "mary celeste" not in searchable:
            return False
        if "vesuvius" in query_lower and "pompeii" in query_lower:
            if "vesuvius" not in searchable and "pompeii" not in searchable:
                return False
        elif "vesuvius" in query_lower and "vesuvius" not in searchable:
            return False
        elif "pompeii" in query_lower and "pompeii" not in searchable:
            return False

        nineteenth_century = (
            "19th century" in query_lower or "1800s" in query_lower
            or "1872" in query_lower or "victorian" in query_lower
        )
        modern_markers = (
            "uss ", "submarine", "aircraft carrier", "nuclear", "world war",
            "wwii", "1940", "1950", "1960", "1970", "1980", "modern",
            "contemporary", "21st century", "hms ", "warship", "naval vessel",
            "naval ship", "royal navy", "ministry of defence", "defence imagery",
            "destroyer", "frigate", "missile", "helicopter deck", "radar mast",
        )
        if nineteenth_century and any(marker in searchable for marker in modern_markers):
            return False
        if "vesuvius" in query_lower and "etna" in searchable and "vesuvius" not in searchable:
            return False
        if "pompeii" in query_lower and "akrotiri" in searchable and "pompeii" not in searchable:
            return False
        return len(tokens) >= 2 and len(matched) >= 2 and bool(title_matched)

    def search_image(self, query, exclude_urls=None):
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
            "gsrsearch": f"filetype:bitmap {clean_query}",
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

        excluded = set(exclude_urls or ())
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
            page_url = "https://commons.wikimedia.org/wiki/" + quote(
                page.get("title", "").replace(" ", "_"), safe=":/"
            )
            if thumbnail in excluded or page_url in excluded:
                print(f"      ♻️ Skipped a visual already used in this video: {page.get('title', 'Untitled file')}")
                continue
            candidates.append({
                "title": page.get("title", "Untitled file"),
                "url": thumbnail,
                "mime": mime,
                "metadata": metadata,
                "license": license_name,
                "page_url": page_url,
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

    def render_image_clip(self, image_path, filename, duration=6, variant=0):
        """Turn one still into a 9:16 H.264 clip with a gentle, varied camera move."""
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
                    x=("iw/2-(iw/zoom/2)" if variant % 2 == 0 else "iw/2-(iw/zoom/2)+(iw-iw/zoom)*0.35"),
                    y=("ih/2-(ih/zoom/2)" if variant % 2 == 0 else "ih/2-(ih/zoom/2)+(ih-ih/zoom)*0.25"),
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

    def render_fallback_image(self, scene, filename, variant=0):
        """Create a subject-aware illustrated poster instead of a blank colour card."""
        output_path = os.path.join(self.assets_dir, filename)
        if os.path.isfile(output_path) and os.path.getsize(output_path) > 0:
            return output_path

        query = str(
            scene.get("visual_1" if variant == 0 else "visual_2")
            or scene.get("keywords") or scene.get("text") or ""
        ).lower()
        seed = sum(ord(char) for char in query) + variant * 97
        rng = random.Random(seed)
        width, height = 1080, 1920
        image = Image.new("RGB", (width, height))
        draw = ImageDraw.Draw(image)

        # Cinematic vertical gradient with restrained texture.
        top = (12, 25, 48)
        bottom = (37, 65, 91)
        for y in range(height):
            t = y / max(1, height - 1)
            color = tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
            draw.line((0, y, width, y), fill=color)
        for _ in range(160):
            x, y = rng.randrange(width), rng.randrange(height)
            radius = rng.randrange(1, 5)
            tone = rng.randrange(35, 75)
            draw.ellipse((x-radius, y-radius, x+radius, y+radius),
                         fill=(tone, tone + 8, tone + 14))

        if any(word in query for word in ("inquiry", "document", "court", "records", "logbook", "newspaper")):
            # Period investigation papers and a sealed evidence folder.
            draw.rectangle((115, 300, 965, 1560), fill=(91, 65, 43), outline=(225, 203, 164), width=16)
            draw.rectangle((150, 330, 930, 1525), fill=(205, 185, 143), outline=(125, 94, 62), width=7)
            for y in range(500, 1330, 105):
                draw.line((230, y, 830, y), fill=(132, 111, 83), width=5)
            draw.ellipse((680, 1190, 840, 1350), fill=(127, 39, 35), outline=(83, 24, 25), width=8)

        elif any(word in query for word in ("captain cabin", "captain's cabin", "cabin", "interior", "quarters")):
            # Wooden ship cabin with a porthole, desk and lantern.
            draw.rectangle((0, 0, width, height), fill=(39, 29, 24))
            for y in range(180, 1500, 115):
                draw.rectangle((0, y, width, y + 9), fill=(94, 63, 42))
            draw.rectangle((310, 260, 770, 820), fill=(19, 35, 45), outline=(155, 112, 67), width=28)
            draw.ellipse((405, 355, 675, 625), fill=(26, 71, 91), outline=(191, 150, 94), width=20)
            draw.line((540, 365, 540, 615), fill=(188, 157, 108), width=8)
            draw.line((420, 490, 660, 490), fill=(188, 157, 108), width=8)
            draw.rectangle((170, 1110, 900, 1240), fill=(101, 65, 39), outline=(42, 28, 20), width=12)
            draw.rectangle((250, 1020, 810, 1115), fill=(154, 111, 68))
            draw.ellipse((760, 700, 860, 800), fill=(223, 167, 77), outline=(75, 45, 25), width=12)

        elif any(word in query for word in ("lifeboat", "life boat", "davits", "abandoned")):
            # Empty lifeboat and davits above Atlantic swells.
            draw.rectangle((0, 1030, width, height), fill=(17, 52, 76))
            for band in range(12):
                y = 1100 + band * 58
                points = [(x, int(y + math.sin(x / 95 + band) * 18)) for x in range(0, width + 1, 20)]
                draw.line(points, fill=(35, 89 + band, 119 + band), width=15)
            draw.line((240, 250, 240, 1120), fill=(30, 27, 25), width=24)
            draw.line((850, 250, 850, 1120), fill=(30, 27, 25), width=24)
            draw.line((240, 280, 850, 280), fill=(30, 27, 25), width=24)
            draw.line((240, 300, 520, 870), fill=(174, 143, 98), width=13)
            draw.line((850, 300, 590, 870), fill=(174, 143, 98), width=13)
            draw.polygon([(330, 820), (770, 820), (700, 1010), (410, 1010)], fill=(113, 75, 43), outline=(26, 22, 18))

        elif any(word in query for word in ("harbor", "harbour", "new york", "port")):
            # 19th-century harbor warehouses and period sailing vessels.
            draw.rectangle((0, 1050, width, height), fill=(30, 76, 101))
            for x, h in ((40, 530), (250, 680), (480, 470), (760, 620), (930, 500)):
                draw.rectangle((x, 1050-h, x+170, 1050), fill=(119, 91, 65), outline=(54, 44, 36), width=10)
                draw.rectangle((x+30, 1050-h+65, x+140, 1050-h+115), fill=(38, 52, 58))
                for wx in (x+35, x+100):
                    for wy in range(1050-h+175, 990, 135):
                        draw.rectangle((wx, wy, wx+28, wy+55), fill=(224, 177, 99))
            for cx in (360, 650):
                draw.polygon([(cx-105, 1150), (cx+105, 1150), (cx+65, 1210), (cx-70, 1210)], fill=(23, 27, 31))
                draw.line((cx, 740, cx, 1150), fill=(24, 27, 31), width=12)
                draw.polygon([(cx-4, 760), (cx-4, 1040), (cx-160, 1040)], fill=(218, 209, 183))

        elif any(word in query for word in ("cargo", "barrels", "hold", "provisions")):
            # Wooden barrels and crates inside a ship's cargo hold.
            draw.rectangle((0, 0, width, height), fill=(47, 34, 25))
            draw.polygon([(0, 0), (1080, 0), (930, 430), (150, 430)], fill=(99, 67, 42))
            for x, y, radius in ((260, 850, 150), (560, 790, 175), (830, 900, 145), (400, 1240, 150)):
                draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=(128, 80, 43), outline=(48, 32, 22), width=16)
                draw.rectangle((x-radius, y-radius//2, x+radius, y+radius//2), fill=(148, 95, 51), outline=(55, 35, 22), width=8)
                for offset in (-radius//2, 0, radius//2):
                    draw.line((x+offset, y-radius+10, x+offset, y+radius-10), fill=(65, 43, 28), width=10)

        elif any(word in query for word in ("map", "route", "navigation", "chart", "compass")):
            # Antique sea chart with coastline, route and compass rose.
            draw.rectangle((75, 250, 1005, 1640), fill=(187, 160, 115), outline=(232, 211, 170), width=14)
            for x in range(120, 980, 90):
                draw.line((x, 275, x, 1615), fill=(145, 123, 91), width=2)
            for y in range(310, 1620, 90):
                draw.line((100, y, 980, y), fill=(145, 123, 91), width=2)
            coast = [(120, 520), (260, 480), (350, 600), (470, 575), (600, 760), (790, 700), (970, 880), (930, 1200), (760, 1280), (640, 1460)]
            draw.line(coast, fill=(74, 104, 79), width=34, joint="curve")
            route = [(210, 1370), (350, 1200), (480, 1080), (600, 920), (760, 800), (870, 600)]
            draw.line(route, fill=(126, 40, 34), width=12)
            for x, y in route:
                draw.ellipse((x-13, y-13, x+13, y+13), fill=(90, 35, 29))
            draw.ellipse((740, 340, 910, 510), outline=(86, 64, 43), width=8)

        elif any(word in query for word in ("deck", "rigging", "mast", "sails")):
            # View from the deck toward rigging and open sea.
            draw.rectangle((0, 0, width, 1100), fill=(34, 69, 94))
            draw.ellipse((760, 210, 900, 350), fill=(224, 198, 143))
            draw.line((540, 150, 540, 1280), fill=(22, 24, 26), width=26)
            draw.line((250, 500, 840, 500), fill=(31, 28, 26), width=20)
            draw.polygon([(550, 180), (550, 490), (320, 490)], fill=(224, 216, 192))
            draw.polygon([(560, 530), (560, 860), (800, 860)], fill=(195, 196, 184))
            draw.polygon([(0, 1180), (1080, 1180), (900, 1920), (180, 1920)], fill=(89, 60, 39))
            for y in range(1250, 1900, 90):
                draw.line((180, y, 900, y), fill=(43, 33, 25), width=8)

        elif any(word in query for word in ("ship", "vessel", "sail", "ocean", "mary celeste", "sea")):
            # Moonlit ocean and a period sailing-ship silhouette.
            draw.ellipse((770, 170, 960, 360), fill=(218, 202, 157))
            for band in range(12):
                y = 1110 + band * 62
                points = []
                for x in range(-20, width + 30, 20):
                    wave_y = y + math.sin((x / 85) + band * .7 + variant) * (10 + band)
                    points.append((x, int(wave_y)))
                draw.line(points, fill=(30 + band * 2, 76 + band * 3, 105 + band * 3),
                          width=18)
            hull = [(260, 1040), (820, 1040), (735, 1150), (360, 1150)]
            draw.polygon(hull, fill=(20, 25, 34))
            draw.line((530, 460, 530, 1050), fill=(18, 22, 30), width=22)
            draw.line((720, 560, 720, 1050), fill=(18, 22, 30), width=17)
            draw.polygon([(540, 490), (540, 860), (300, 860)], fill=(218, 211, 188))
            draw.polygon([(555, 520), (555, 850), (690, 850)], fill=(183, 184, 174))
            draw.polygon([(730, 590), (730, 900), (920, 900)], fill=(214, 207, 185))
            draw.line((180, 1155, 910, 1155), fill=(10, 18, 30), width=16)

        elif any(word in query for word in ("cast", "victim", "plaster", "body")):
            # Respectful non-graphic archaeological plaster-cast display.
            draw.rectangle((80, 320, 1000, 1650), fill=(164, 144, 113), outline=(81, 65, 48), width=18)
            draw.rectangle((150, 1420, 930, 1500), fill=(94, 74, 54))
            for x, y, scale in ((350, 1050, 1.0), (650, 1100, .82)):
                draw.ellipse((x-75*scale, y-250*scale, x+75*scale, y-100*scale), fill=(215, 203, 177), outline=(120, 106, 84), width=8)
                draw.ellipse((x-115*scale, y-110*scale, x+115*scale, y+150*scale), fill=(215, 203, 177), outline=(120, 106, 84), width=8)
                draw.line((x-60*scale, y+100*scale, x-150*scale, y+260*scale), fill=(215, 203, 177), width=32)

        elif any(word in query for word in ("fresco", "mosaic", "wall art")):
            # Roman fresco-inspired framed wall panel.
            draw.rectangle((60, 250, 1020, 1680), fill=(151, 53, 43), outline=(210, 173, 125), width=28)
            draw.rectangle((130, 330, 950, 1600), outline=(235, 207, 151), width=18)
            draw.rectangle((190, 410, 890, 1500), fill=(190, 126, 82))
            draw.arc((290, 600, 790, 1180), 190, 350, fill=(64, 54, 45), width=28)
            draw.ellipse((440, 650, 650, 860), fill=(210, 175, 132))
            draw.polygon([(420, 870), (680, 870), (760, 1330), (340, 1330)], fill=(56, 66, 68))

        elif any(word in query for word in ("thermopolium", "bakery", "bread", "oven", "counter")):
            # Roman street-food counter and bread oven.
            draw.rectangle((80, 920, 1000, 1620), fill=(143, 117, 83), outline=(73, 60, 45), width=20)
            draw.rectangle((130, 820, 950, 970), fill=(198, 174, 131), outline=(76, 60, 44), width=16)
            for x in (280, 540, 800):
                draw.ellipse((x-100, 650, x+100, 850), fill=(174, 127, 70), outline=(84, 59, 34), width=14)
                draw.arc((x-70, 680, x+70, 810), 180, 360, fill=(235, 205, 146), width=14)
            draw.arc((260, 1120, 820, 1780), 180, 360, fill=(56, 44, 34), width=40)

        elif any(word in query for word in ("excavation", "archaeolog", "aerial", "dig site")):
            # Archaeological excavation grid and marked finds.
            draw.rectangle((60, 250, 1020, 1680), fill=(164, 132, 88), outline=(88, 69, 46), width=16)
            for x in range(150, 980, 165):
                draw.line((x, 280, x, 1650), fill=(215, 191, 145), width=6)
            for y in range(400, 1650, 170):
                draw.line((90, y, 990, y), fill=(215, 191, 145), width=6)
            for x, y in ((300, 650), (700, 900), (460, 1300)):
                draw.ellipse((x-40, y-40, x+40, y+40), fill=(82, 56, 37), outline=(231, 203, 157), width=8)

        elif any(word in query for word in ("volcano", "vesuvius", "eruption", "lava", "ash", "pyroclastic")):
            # Eruption plume, volcanic cone, glowing lava and a Roman skyline.
            for cx, cy, radius in [(540, 420, 210), (390, 500, 150), (680, 520, 190),
                                   (500, 650, 190), (760, 690, 150)]:
                draw.ellipse((cx-radius, cy-radius, cx+radius, cy+radius),
                             fill=(92, 96, 105))
            draw.polygon([(120, 1320), (330, 950), (470, 760), (570, 970),
                          (770, 1000), (1010, 1320)], fill=(54, 57, 61))
            draw.polygon([(455, 795), (570, 970), (680, 1000), (585, 900)],
                         fill=(174, 72, 35))
            draw.line([(560, 950), (520, 1120), (600, 1220), (565, 1320)],
                     fill=(255, 115, 35), width=26)
            for x in range(30, width, 70):
                base_y = rng.randrange(1370, 1590)
                draw.rectangle((x, base_y-110, x+45, 1780), fill=(25, 30, 37))
                draw.polygon([(x-12, base_y-110), (x+22, base_y-155),
                              (x+57, base_y-110)], fill=(25, 30, 37))
                for wx in (x+9, x+29):
                    draw.rectangle((wx, base_y-82, wx+8, base_y-56),
                                   fill=(225, 161, 75))

        elif any(word in query for word in ("ruin", "roman", "temple", "column", "forum")):
            # Ancient stone colonnade with a ruined arch and masonry.
            stone = (151, 126, 91)
            dark = (57, 55, 52)
            draw.rectangle((0, 1420, width, 1920), fill=(81, 69, 55))
            for x in (140, 410, 690, 940):
                draw.rectangle((x-45, 730, x+45, 1470), fill=stone)
                draw.rectangle((x-68, 700, x+68, 770), fill=(183, 157, 118))
                draw.rectangle((x-62, 1440, x+62, 1510), fill=(126, 105, 79))
                for y in range(810, 1400, 100):
                    draw.line((x-38, y, x+38, y), fill=(115, 97, 73), width=5)
            draw.arc((300, 470, 800, 1040), 180, 360, fill=(174, 149, 113), width=85)
            for _ in range(70):
                x, y = rng.randrange(width), rng.randrange(1300, 1900)
                draw.polygon([(x, y), (x+25, y-12), (x+42, y+18)],
                             fill=(110, 93, 72))

        elif any(word in query for word in ("map", "route", "navigation", "location")):
            # Antique map with a plotted route and compass rose.
            draw.rectangle((85, 260, 995, 1580), fill=(178, 151, 108),
                           outline=(225, 204, 159), width=12)
            for x in range(120, 980, 90):
                draw.line((x, 280, x, 1560), fill=(135, 118, 88), width=2)
            for y in range(320, 1560, 90):
                draw.line((110, y, 970, y), fill=(135, 118, 88), width=2)
            route = [(220, 1280), (340, 1120), (460, 1040), (610, 860),
                     (760, 760), (850, 560)]
            draw.line(route, fill=(120, 42, 36), width=13)
            for x, y in route:
                draw.ellipse((x-15, y-15, x+15, y+15), fill=(84, 38, 32))
            draw.ellipse((720, 340, 900, 520), outline=(85, 66, 45), width=8)
            draw.line((810, 350, 810, 510), fill=(85, 66, 45), width=8)
            draw.line((735, 430, 885, 430), fill=(85, 66, 45), width=8)

        elif any(word in query for word in ("space", "planet", "star", "galaxy", "orbit", "science")):
            # Scientific orbital illustration.
            for cx, cy, radius, color in [(550, 940, 250, (78, 134, 164)),
                                          (550, 940, 390, (85, 108, 142)),
                                          (550, 940, 520, (90, 93, 130))]:
                draw.ellipse((cx-radius, cy-radius, cx+radius, cy+radius),
                             outline=color, width=5)
            draw.ellipse((390, 780, 710, 1100), fill=(205, 143, 82))
            for _ in range(120):
                x, y = rng.randrange(width), rng.randrange(height)
                draw.ellipse((x, y, x+3, y+3), fill=(210, 218, 225))

        else:
            # Editorial abstract graphic with depth, arcs and layered shapes.
            draw.ellipse((180, 350, 900, 1070), fill=(40, 87, 119))
            draw.ellipse((300, 470, 780, 950), fill=(23, 52, 82))
            draw.arc((90, 280, 990, 1180), 190, 345, fill=(205, 164, 101), width=12)
            draw.arc((170, 390, 910, 1090), 15, 165, fill=(125, 176, 187), width=8)
            for i in range(7):
                y = 1250 + i * 65
                draw.line((90, y, 990, y + (i % 2) * 25),
                          fill=(65 + i * 5, 94 + i * 4, 119 + i * 3), width=5)

        # Keep the artwork clean; spoken captions are rendered separately.
        image.save(output_path, format="PNG", optimize=True)
        return output_path

    def render_text_fallback_clip(self, scene, filename, variant=0, duration=6):
        """Render a subject-aware motion graphic when neither stock nor AI video exists."""
        image_path = self.render_fallback_image(
            scene, f"fallback_scene_{scene.get('id', 0)}_{variant}.png", variant
        )
        if not image_path:
            return None
        return self.render_image_clip(
            image_path, filename, duration=duration, variant=variant
        )

    def _load_scene_video_workflow(self):
        """Load the selected scene workflow and prompt-node settings from Studio or env."""
        studio_dir = os.getenv("STUDIO_DATA_DIR", os.path.join("data", "studio"))
        settings = {}
        try:
            with open(os.path.join(studio_dir, "settings.json"), "r", encoding="utf-8") as handle:
                settings = json.load(handle)
        except (OSError, ValueError):
            settings = {}
        scene_settings = settings.get("scene_generation", {}) if isinstance(settings, dict) else {}

        workflow_id = (
            os.getenv("COMFYUI_SCENE_WORKFLOW_ID", "").strip()
            or str(scene_settings.get("workflow_id", "")).strip()
        )
        workflow_file = os.getenv("COMFYUI_SCENE_WORKFLOW_FILE", "").strip()
        if not workflow_id and not workflow_file:
            return None

        if workflow_id:
            import re
            slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", workflow_id).strip("-_").lower()
            if not slug or len(slug) > 64:
                raise ValueError("COMFYUI_SCENE_WORKFLOW_ID is invalid.")
            path = os.path.join(studio_dir, "workflows", slug + ".json")
        else:
            path = workflow_file

        with open(path, "r", encoding="utf-8") as handle:
            workflow = json.load(handle)
        if not isinstance(workflow, dict) or not workflow:
            raise ValueError("ComfyUI scene workflow must be a non-empty API-format object.")

        node_id = (
            os.getenv("COMFYUI_SCENE_PROMPT_NODE_ID", "").strip()
            or str(scene_settings.get("prompt_node_id", "")).strip()
        )
        input_name = (
            os.getenv("COMFYUI_SCENE_PROMPT_INPUT", "").strip()
            or str(scene_settings.get("prompt_input", "text")).strip()
            or "text"
        )
        prefer_ai = str(scene_settings.get("prefer_ai", False)).lower() in {"1", "true", "yes"}
        workflow_label = workflow_id or os.path.basename(workflow_file)
        return workflow, node_id, input_name, prefer_ai, workflow_label

    def _prefer_ai_scenes(self):
        override = os.getenv("COMFYUI_PREFER_AI_SCENES")
        if override is not None:
            return override.strip().lower() in {"1", "true", "yes"}
        studio_dir = os.getenv("STUDIO_DATA_DIR", os.path.join("data", "studio"))
        try:
            with open(os.path.join(studio_dir, "settings.json"), "r", encoding="utf-8") as handle:
                settings = json.load(handle)
            value = settings.get("scene_generation", {}).get("prefer_ai", False)
            return str(value).lower() in {"1", "true", "yes"}
        except (OSError, ValueError, AttributeError):
            return False

    def render_comfy_scene_clip(self, query, filename, duration=5, variant=0):
        """Generate one short scene through the user's own ComfyUI/Wan workflow."""
        try:
            configured = self._load_scene_video_workflow()
            if configured is None:
                return None
            workflow, node_id, input_name, _prefer_ai, workflow_label = configured
            if not node_id or node_id not in workflow:
                raise ValueError(
                    "Select a positive prompt node in AI Video Studio before enabling scene generation."
                )
            node = workflow[node_id]
            if not isinstance(node, dict) or not isinstance(node.get("inputs"), dict):
                raise ValueError("Configured ComfyUI prompt node has no inputs object.")
            if input_name not in node["inputs"]:
                raise ValueError(f"Prompt input {input_name!r} is not present on the selected node.")

            prompt = (
                f"{query}. Cinematic documentary footage, historically accurate details, "
                "realistic lighting, coherent subject, vertical portrait composition, "
                "no subtitles, no captions, no written text, no logos."
            )
            node["inputs"][input_name] = prompt

            # Adapt common video-latent nodes to portrait output and a short shot.
            width = int(os.getenv("COMFYUI_SCENE_WIDTH", "704"))
            height = int(os.getenv("COMFYUI_SCENE_HEIGHT", "1280"))
            frames = int(os.getenv("COMFYUI_SCENE_FRAMES", "81"))
            for candidate in workflow.values():
                if not isinstance(candidate, dict):
                    continue
                inputs = candidate.get("inputs", {})
                if not isinstance(inputs, dict):
                    continue
                node_type = str(candidate.get("class_type", ""))
                if node_type in {"Wan22ImageToVideoLatent", "EmptyHunyuanLatentVideo"}:
                    if "width" in inputs:
                        inputs["width"] = width
                    if "height" in inputs:
                        inputs["height"] = height
                    if "length" in inputs:
                        inputs["length"] = frames

            prompt_id = self.comfyui.submit({"workflow": workflow})
            timeout = float(os.getenv("COMFYUI_SCENE_TIMEOUT_SECONDS", "1200"))
            self.comfyui.wait_for_completion(prompt_id, timeout=timeout, poll_interval=3)
            video_outputs = [
                item for item in self.comfyui.outputs(prompt_id)
                if item.get("media_type") == "video"
            ]
            if not video_outputs:
                raise ComfyUIError("ComfyUI completed but returned no video output.")
            output = video_outputs[0]
            extension = os.path.splitext(str(output.get("filename", "")))[1] or ".mp4"
            destination = os.path.join(
                self.assets_dir, os.path.splitext(filename)[0] + extension
            )
            result = self.comfyui.download_output(output, destination)
            if not os.path.isfile(result) or os.path.getsize(result) == 0:
                raise ComfyUIError("Downloaded ComfyUI scene is empty.")
            print(f"      🎥 Generated scene with self-hosted ComfyUI: {os.path.basename(result)}")
            self._generation_provenance.append({
                "provider": "ComfyUI",
                "workflow": workflow_label,
                "model_label": os.getenv("COMFYUI_SCENE_MODEL", "model defined by workflow"),
                "prompt": prompt,
                "output_file": os.path.basename(result),
                "resolution": {"width": width, "height": height},
                "frames": frames,
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
            return result
        except Exception as error:
            print(f"      ⚠️ ComfyUI scene generation unavailable: {error}")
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
        entries = list(self._attributions)
        music_path = os.getenv("BACKGROUND_MUSIC_FILE", "").strip()
        if music_path and os.path.isfile(music_path):
            license_path = music_path + ".license.txt"
            license_note = (
                f"User-supplied background music: {os.path.basename(music_path)}. "
                f"License evidence: {os.path.basename(license_path)}."
                if os.path.isfile(license_path)
                else f"User-supplied background music: {os.path.basename(music_path)}. "
                     "No adjacent .license.txt file was found; verify rights before publishing."
            )
            entries.append(license_note)
        if not entries:
            return
        with open(self.attribution_path, "w", encoding="utf-8") as output:
            output.write(
                "Media attribution and user-supplied media notes for this generated video. "
                "Preserve these records when publishing or redistributing the video.\n\n"
            )
            output.write("\n".join(entries))

    def _save_generation_provenance(self):
        if not self._generation_provenance:
            return
        payload = {
            "job_id": self.job_id,
            "provider": "self-hosted",
            "generated_assets": self._generation_provenance,
        }
        with open(self.provenance_path, "w", encoding="utf-8") as output:
            json.dump(payload, output, ensure_ascii=False, indent=2)
        print(f"🧾 AI generation provenance saved to: {self.provenance_path}")

    def get_videos(self, script_data):
        """Build each scene from licensed stock and/or user-controlled AI video."""
        print("🎞️ Building scene clips from licensed Commons media and self-hosted AI video...")
        video_pairs = []
        used_sources = set()
        prefer_ai = self._prefer_ai_scenes()
        for scene in script_data:
            scene_id = scene["id"]
            queries = (
                scene.get("visual_1", scene.get("keywords", "historical archive")),
                scene.get("visual_2", scene.get("visual_1", scene.get("keywords", "historical archive"))),
            )
            paths, records = [None, None], [None, None]

            # AI-first mode is explicit in Studio; otherwise use free licensed
            # stock first and spend local GPU time only for missing visuals.
            if prefer_ai:
                for index, query in enumerate(queries):
                    paths[index] = self.render_comfy_scene_clip(
                        query,
                        f"scene_{scene_id}_{'a' if index == 0 else 'b'}.mp4",
                        duration=6,
                        variant=index,
                    )

            for index, query in enumerate(queries):
                if paths[index]:
                    continue
                record = self.search_image(query, exclude_urls=used_sources)
                records[index] = record
                if not record:
                    continue
                suffix = "a" if index == 0 else "b"
                image_path = self.download_image(record, f"scene_{scene_id}_{suffix}")
                clip_path = self.render_image_clip(
                    image_path, f"scene_{scene_id}_{suffix}.mp4"
                ) if image_path else None
                if clip_path:
                    self._record_attribution(record)
                    paths[index] = clip_path
                    used_sources.update({record.get('url', ''), record.get('page_url', '')})

            # When stock is missing, generate only those slots with the selected
            # ComfyUI workflow. Existing licensed images are retained.
            if not prefer_ai:
                for index, query in enumerate(queries):
                    if paths[index]:
                        continue
                    generated = self.render_comfy_scene_clip(
                        query,
                        f"scene_{scene_id}_{'a' if index == 0 else 'b'}.mp4",
                        duration=6,
                        variant=index,
                    )
                    if generated:
                        paths[index] = generated

            stock_count = sum(1 for index, path in enumerate(paths)
                              if path and records[index])
            path_a, path_b = paths
            if path_a and path_b:
                video_pairs.append((path_a, path_b))
                if stock_count == 2:
                    print(f"   ✅ Scene {scene_id}: two licensed, relevant visuals ready.")
                elif stock_count == 1:
                    print(f"   ✅ Scene {scene_id}: licensed stock plus self-hosted AI video ready.")
                else:
                    print(f"   🎥 Scene {scene_id}: two self-hosted AI video shots ready.")
                continue

            # Last resort before a designed graphic: reuse one verified source
            # image with a different camera move, never an unrelated photograph.
            usable_index = 0 if path_a else 1
            usable = paths[usable_index]
            record = records[usable_index]
            if usable and record:
                image_path = self.download_image(record, f"scene_{scene_id}_fallback")
                alternate = self.render_image_clip(
                    image_path, f"scene_{scene_id}_alternate.mp4", variant=1
                ) if image_path else None
                if alternate:
                    video_pairs.append((usable, alternate) if usable_index == 0 else (alternate, usable))
                    print(f"   ⚠️ Scene {scene_id}: one verified image reused with a different camera move.")
                    continue

            # Final fallback is a subject-aware illustrated motion graphic,
            # not a flat colour card or a duplicated subtitle.
            fallback_a = self.render_text_fallback_clip(
                scene, f"scene_{scene_id}_fallback_a.mp4", variant=0
            )
            fallback_b = self.render_text_fallback_clip(
                scene, f"scene_{scene_id}_fallback_b.mp4", variant=1
            )
            if fallback_a and fallback_b:
                video_pairs.append((fallback_a, fallback_b))
                print(f"   ⚠️ Scene {scene_id}: subject-aware illustrated fallback used.")
            else:
                video_pairs.append(None)
                print(f"   ❌ Scene {scene_id}: all visual sources failed.")

        self._save_attributions()
        self._save_generation_provenance()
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

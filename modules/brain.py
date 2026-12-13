import os
import json
import re
import time
import hashlib
from pathlib import Path
from google import genai
from modules.providers.ollama import OllamaClient
from dotenv import load_dotenv

load_dotenv()

DEFAULT_MODEL = "gemini-3.8-flash"
DEFAULT_FALLBACK_MODELS = ("gemini-3.5-flash-lite", "gemini-3.5-flash")

# Gemini returns these when it is overloaded or rate-limiting rather than when
# the request itself is wrong, so they are worth waiting out.
RETRYABLE_STATUSES = (429, 500, 502, 503, 504)

# Longest a single retry will sleep. A daily-quota 429 reports delays far past
# anything worth blocking a run on.
MAX_RETRY_WAIT = 90

def _get_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set. Create a .env file or set the environment variable before running.")
    return genai.Client(api_key=api_key)

def _get_model():
    # An unset CI variable arrives as an empty string, not as None.
    return os.getenv("GEMINI_MODEL") or DEFAULT_MODEL

def _is_daily_quota_error(error):
    """Daily free-tier exhaustion cannot recover by retrying within this run."""
    message = str(error).lower()
    return (
        "per day limit exceeded" in message
        or "requests_per_day" in message
        or "requestsperday" in message
        or "generate_content_free_tier_requests" in message
        or "generate_requests_per_day" in message
        or "daily quota" in message
    )


def _is_retryable(error):
    # A daily quota is a hard stop until the provider resets the allowance.
    if _is_daily_quota_error(error):
        return False
    status = getattr(error, "code", None) or getattr(error, "status_code", None)
    # 503 overload responses may still consume a request allowance; fail over
    # immediately rather than burning quota on repeated retries.
    if status == 503:
        return False
    if status in RETRYABLE_STATUSES:
        return True
    # Not every client error exposes a numeric code, so fall back to the text.
    text = str(error)
    return any(str(code) in text for code in RETRYABLE_STATUSES)

def _retry_delay(error):
    """
    Reads the retryDelay Gemini attaches to a 429. Plain backoff is often
    shorter than what the server actually wants, which just burns the retries.
    """
    match = re.search(r"'retryDelay':\s*'(\d+(?:\.\d+)?)s'", str(error))
    if not match:
        return None
    # Cap it: a daily quota reports delays no run should sit and wait out.
    return min(float(match.group(1)) + 1, MAX_RETRY_WAIT)

def _model_candidates():
    """Return unique configured model plus independent-quota fallback models."""
    primary = _get_model()
    configured = os.getenv("GEMINI_FALLBACK_MODELS")
    fallbacks = (
        [item.strip() for item in configured.split(",") if item.strip()]
        if configured is not None
        else list(DEFAULT_FALLBACK_MODELS)
    )
    return list(dict.fromkeys([primary, *fallbacks]))


def _generate(prompt, retries=2, json_mode=False):
    """Generate with a local Ollama model or Gemini, according to configuration.

    LLM_PROVIDER=ollama avoids remote API quotas entirely. In auto mode, Gemini
    is attempted first when configured, then Ollama when an explicit local
    model/server setting is present.
    """
    provider = (os.getenv("LLM_PROVIDER") or "auto").strip().lower()
    if provider in {"ollama", "local"}:
        return OllamaClient().generate(prompt, json_mode=json_mode)
    if provider not in {"auto", "gemini"}:
        raise ValueError("LLM_PROVIDER must be one of: auto, gemini, ollama.")

    last_error = None
    client = None
    try:
        client = _get_client()
    except Exception as error:
        last_error = error

    if client is not None:
        for model in _model_candidates():
            for attempt in range(retries):
                try:
                    print(f"   🤖 Gemini request using {model}...")
                    config = {"response_mime_type": "application/json"} if json_mode else None
                    return client.models.generate_content(
                        model=model, contents=prompt, config=config
                    )
                except Exception as error:
                    last_error = error
                    if _is_daily_quota_error(error):
                        print(f"   ⛔ Daily quota exhausted for {model}; trying the next model.")
                        break
                    if not _is_retryable(error) or attempt == retries - 1:
                        print(f"   ⚠️ {model} unavailable; moving to the next model if available.")
                        break
                    wait = _retry_delay(error) or 2 ** (attempt + 1)
                    print(f"   ⚠️ {model} rate-limited. One bounded retry in {wait:.0f}s...")
                    time.sleep(wait)

    if provider == "gemini":
        raise RuntimeError(
            "Gemini was selected but no configured Gemini model is available. "
            f"Last error: {last_error}"
        ) from last_error

    if os.getenv("OLLAMA_MODEL") or os.getenv("OLLAMA_URL"):
        try:
            print(f"   🧠 Falling back to local Ollama model {os.getenv('OLLAMA_MODEL', 'qwen2.5:3b')}...")
            return OllamaClient().generate(prompt, json_mode=json_mode)
        except Exception as error:
            last_error = error

    raise RuntimeError(
        "No configured LLM provider is available. Configure Gemini or set "
        "LLM_PROVIDER=ollama and install/pull a local Ollama model. "
        f"Last error: {last_error}"
    ) from last_error

class ContentBrain:
    def get_trending_topic(self):
        """
        In a full build, this would scrape Google Trends or Twitter.
        For now, we ask Gemini to pick a viral niche topic.
        """
        prompts = (
            "Choose one specific, fact-checkable topic for an English YouTube Short "
            "in the unsolved mysteries and strange history niche. Prefer a documented "
            "historical mystery, unexplained artifact, lost place, unusual discovery, "
            "or a well-sourced historical puzzle. Avoid recent breaking news, generic "
            "fun facts, conspiracy claims presented as facts, and topics with weak evidence. "
            "Return only the topic name."
        )
        try:
            response = _generate(prompts)
            topic = response.text.strip()
        except Exception as error:
            topic = "The Mary Celeste: what the evidence really tells us"
            print(f"⚠️ Topic AI unavailable ({error}); using a safe built-in topic.")
        print(f"🎯 Selected Topic: {topic}")
        return topic

    @staticmethod
    def _offline_script(topic, lang):
        """Small, factuality-safe script fallback when every remote LLM quota is exhausted."""
        topic = str(topic).strip()
        templates = {
            "ar-TN": [
                f"الحكاية الكلّ تبدأ من سؤال: شنوّة نعرفوا بالضبط على {topic}؟",
                "قبل ما نصدّقوا أي رواية، يلزمنا نفرّقوا بين المعلومة والدليل والتخمين.",
                "أوّل خطوة هي نرجعوا للمصادر الأصلية ونشوفوا شنوّة تثبت فعلاً.",
                "بعدها نقارنوا الروايات ونفتّشوا على التفاصيل اللي تتعاود في أكثر من مصدر.",
                "التفصيل الصغير ساعات يبدّل فهمنا للحكاية الكلّ.",
                "أما غياب الدليل موش دليل على أي تفسير خارق أو مؤامرة.",
                "النتيجة الأقوى هي اللي تصمد قدّام الأسئلة والمقارنة والتحقّق.",
                "والسؤال اللي يبقى: شنوّة الدليل الجديد اللي ينجم يبدّل الصورة؟",
            ],
            "ar": [
                f"تبدأ الحكاية بسؤال واحد: ماذا نعرف فعلاً عن {topic}؟",
                "قبل تصديق أي رواية، يجب التمييز بين المعلومة والدليل والتخمين.",
                "الخطوة الأولى هي الرجوع إلى المصادر الأصلية وما تثبته فعلاً.",
                "ثم نقارن الروايات ونبحث عن التفاصيل التي تتكرر في مصادر مستقلة.",
                "أحياناً تفصيل صغير يغيّر فهم القصة بأكملها.",
                "لكن غياب الدليل لا يثبت تفسيراً خارقاً أو مؤامرة.",
                "التفسير الأقوى هو الذي يصمد أمام الأسئلة والتحقق.",
                "ويبقى السؤال: ما الدليل الجديد الذي قد يغيّر الصورة؟",
            ],
            "en": [
                f"It starts with one question: what do we actually know about {topic}?",
                "The first challenge is separating documented facts from guesses.",
                "A reliable investigation begins with original records and evidence.",
                "Then independent accounts are compared for details they share.",
                "One overlooked detail can change how the whole story is understood.",
                "But missing evidence does not prove a supernatural or conspiratorial claim.",
                "The strongest explanation is the one that survives careful checking.",
                "So what new evidence could change the story next?",
            ],
            "pt-BR": [
                f"Tudo começa com uma pergunta: o que realmente sabemos sobre {topic}?",
                "O primeiro passo é separar fatos documentados de suposições.",
                "Uma investigação confiável começa pelas fontes e evidências originais.",
                "Depois, relatos independentes são comparados.",
                "Um detalhe ignorado pode mudar a compreensão de toda a história.",
                "Mas a falta de provas não confirma uma teoria extraordinária.",
                "A explicação mais forte é aquela que resiste à verificação.",
                "Que nova evidência poderia mudar essa história?",
            ],
        }
        texts = templates.get(lang, templates["en"])
        topic_lower = topic.lower()
        if "mary celeste" in topic_lower:
            visuals = [
                ("Mary Celeste 1872 sailing ship archival illustration", "Mary Celeste 19th century brigantine Atlantic Ocean"),
                ("Mary Celeste New York harbor 1872 historical ship", "Mary Celeste 19th century merchant sailing vessel"),
                ("Mary Celeste 19th century sailing ship captain cabin", "Mary Celeste deck 1872 historical illustration"),
                ("Mary Celeste abandoned ship Atlantic 1872", "Mary Celeste 19th century sailing ship davits lifeboat"),
                ("Mary Celeste Atlantic Ocean 1872 merchant sailing ship", "Mary Celeste 19th century sailing ship storm painting"),
                ("Mary Celeste cargo hold barrels 1872", "Mary Celeste 19th century brigantine cargo deck"),
                ("Mary Celeste 1872 maritime inquiry documents", "Mary Celeste 19th century court investigation records"),
                ("Mary Celeste 1872 brigantine historical illustration", "Mary Celeste 19th century Atlantic sailing ship"),
            ]
        elif "pompeii" in topic_lower or "vesuvius" in topic_lower:
            visuals = [
                ("Mount Vesuvius eruption 79 AD Pompeii painting", "ancient Roman Pompeii city ruins"),
                ("Pompeii ancient Roman forum ruins 79 AD", "Pompeii basilica Roman columns"),
                ("Mount Vesuvius 79 AD eruption ash cloud", "ancient Pompeii Roman city ash"),
                ("Pompeii pyroclastic surge 79 AD illustration", "Pompeii ancient Roman street volcanic ash"),
                ("Pompeii volcanic ash layers 79 AD", "Pompeii ancient Roman thermopolium counter"),
                ("Pompeii 18th century archaeological excavation", "House of the Vettii Pompeii Roman fresco"),
                ("Pompeii plaster casts victims 79 AD", "Pompeii Giuseppe Fiorelli plaster cast technique"),
                ("Pompeii aerial archaeological ruins Mount Vesuvius", "Pompeii ancient Roman mosaic"),
            ]
        else:
            topic_term = re.sub(r"[^a-zA-Z0-9 -]", " ", topic).strip()[:48]
            visuals = [
                (f"{topic_term} historical archival photograph", f"{topic_term} original historical document"),
                (f"{topic_term} named location historical image", f"{topic_term} period map"),
                (f"{topic_term} original artifact museum", f"{topic_term} archival illustration"),
                (f"{topic_term} documented event historical photograph", f"{topic_term} period newspaper"),
                (f"{topic_term} physical evidence closeup", f"{topic_term} historical site"),
                (f"{topic_term} original records archive", f"{topic_term} named artifact detail"),
                (f"{topic_term} historical location aerial view", f"{topic_term} museum evidence display"),
                (f"{topic_term} archival illustration", f"{topic_term} original document"),
            ]
        return [
            {"id": index + 1, "text": text, "visual_1": visuals[index][0],
             "visual_2": visuals[index][1], "mood": "documentary",
             "offline_fallback": True}
            for index, text in enumerate(texts)
        ]

    def generate_script(self, topic, lang="en"):
        """
        Generates a structured JSON script with visual cues.
        """
        lang_instruction = {
            "en": "Strictly in English",
            "pt-BR": "Strictly in Brazilian Portuguese",
            "ar": "Strictly in clear, natural Modern Standard Arabic (العربية الفصحى المعاصرة)",
            "ar-TN": "Strictly in natural Tunisian Arabic dialect (الدارجة التونسية), as spoken in Tunisia; avoid switching to Moroccan or Egyptian dialect",
        }.get(lang, "Strictly in English")
        print(f"📝 Writing script in {lang} for: {topic}...")

        # Persist successful scripts so reruns do not spend another Gemini request.
        cache_root = Path(os.getenv("SCRIPT_CACHE_DIR", "assets/script_cache"))
        cache_key = hashlib.sha256(f"{lang}\\0{topic.strip()}".encode("utf-8")).hexdigest()
        cache_file = cache_root / f"{cache_key}.json"
        try:
            if cache_file.is_file():
                cached = self._sanitize(json.loads(cache_file.read_text(encoding="utf-8")))
                if cached:
                    is_offline = any(scene.get("offline_fallback") for scene in cached)
                    cache_fresh = cache_file.stat().st_mtime > time.time() - 86400
                    if not is_offline or not os.getenv("GEMINI_API_KEY") or cache_fresh:
                        print(f"   ♻️ Reusing cached script for: {topic}")
                        return cached
                    print("   🔄 Offline script cache expired; retrying the remote models.")
        except (OSError, json.JSONDecodeError):
            print("   ⚠️ Script cache unreadable; generating a fresh script.")

        context_path = Path(__file__).resolve().parent.parent / "prompts" / "channel1_context.md"
        try:
            channel_context = context_path.read_text(encoding="utf-8")
        except OSError:
            channel_context = ""
        prompt = f"""
    CHANNEL EDITORIAL CONTEXT:
    {channel_context}

    LANGUAGE OVERRIDE:
    The requested output language is {lang_instruction}. This overrides any English-only audience,
    narration, or voice instructions in the editorial context. Write every spoken scene naturally
    for viewers of the requested language. Keep Wikimedia visual search terms in English.

    You are the lead scriptwriter for a high-retention "Edutainment" YouTube Shorts channel.
    Topic: {topic}

    ### GOAL:
    Create a script where every sentence has a "Visual Switch". 
    To keep retention high, we need TWO distinct, historically relevant visual searches for every scene.

    ### 1. SCRIPT REQUIREMENTS (The Voiceover):
    - **Language:** Write the text strictly in {lang_instruction}.
    - **Perspective:** Strictly **3rd Person** ("Scientists found..." / "Cientistas descobriram...").
    - **Tone:** Engaging, fast-paced, logical. No fluff.
    - **Structure:** 8-9 Scenes total.
    - **Flow:** Hook -> Context -> Mechanism (How it works) -> Twist -> Outro.

    ### 2. VISUAL REQUIREMENTS (Dual Visuals):
    - For EVERY scene, provide TWO distinct search terms in **ENGLISH** (Wikimedia Commons search works best with concise English terms):
      - **visual_1:** Matches the *start* of the sentence.
      - **visual_2:** Matches the *end* of the sentence or provides a reaction/context.
    - **Strictly Literal:** If the text is "The economy crashed," do NOT search "sad man". Search "Stock market red chart".
    - **Search Precision:** Use 4-8 concrete English words. Every query must include the exact named subject (for example, Mary Celeste or Mount Vesuvius) and the correct period/date when historically relevant (for example, 1872 or 79 AD).
    - **Temporal Accuracy:** Never use a modern ship, submarine, building, uniform, vehicle, instrument, or photograph to illustrate a 19th-century or ancient event. Include the era in the query and select period-matched evidence.
    - **Named-entity consistency:** If the topic is about one named ship, person, place, or event, repeat its exact name in both visual queries for every scene unless the scene explicitly concerns a different named object.
    - **No broad substitutes:** Do not use a generic ship interior, generic volcano, generic Roman ruin, or generic map when the narration refers to a specific historical subject and period.
    - **No Generic Filler:** Do not use generic "woman portrait", "man portrait", "office", "sad person", or unrelated mood imagery unless that exact person or setting is essential to the narrated fact.
    - **Evidence-led visuals:** Prefer archival photographs, maps, original documents, named ships, archaeological sites, buildings, and physical objects directly tied to the topic.
    - **Scene relevance:** Both visual searches must illustrate the actual narration, not merely share its mood or broad category.
    - **No fabricated specificity:** Never invent a named person, ship, location, photograph, or historical artifact that the narration does not mention.
    - **Searchable evidence:** Prefer the exact named subject and physical evidence; do not use generic portraits, cinematic stock phrases, or mood words as substitutes.

    ### OUTPUT FORMAT (Strict JSON):
    [
        {{
            "id": 1,
            "text": "In 1995, fourteen wolves were released into Yellowstone Park, and they changed the rivers.",
            "visual_1": "wolves running snow aerial",
            "visual_2": "river flowing forest drone",
            "mood": "intriguing" 
        }},
        {{
            "id": 2,
            "text": "It sounds impossible, but the biology is actually simple math.",
            "visual_1": "person shocked looking at camera",
            "visual_2": "blackboard math equations chalk",
            "mood": "educational"
        }}
    ]
    """
    #     prompt = f"""
    # You are a master visual storyteller creating a viral YouTube Short.
    # Topic: {topic}
    
    # ### CRITICAL REQUIREMENTS:
    # 1. **Perspective:** Strictly **3rd Person** (e.g., "Scientists discovered..." or "The world changed..."). No "I" or "You".
    # 2. **Tone:** Cinematic, high-stakes, and slightly exaggerated.
    #    - Use **Power Words**: Instead of "big," use "colossal." Instead of "scary," use "terrifying."
    #    - The vibe should be "Mystery Documentary" (like Vox or National Geographic but faster).
    # 3. **Length:** Exactly **8 to 9 scenes**. Total read time 40-50 seconds.
    # 4. **Visual Strategy:** Keywords must describe historically relevant imagery that can be found in Wikimedia Commons.
    #    - Use simple, broad nouns: "storm clouds", "ancient ruins", "laboratory microscope".
    #    - Avoid complex actions or specific people.
    
    # ### STRUCTURE GUIDE:
    # - **Scene 1 (The Hook):** A mind-blowing statement or paradox. Grab attention immediately.
    # - **Scene 2-3 (The Mystery):** Establish why this is strange, dangerous, or important.
    # - **Scene 4-7 (The Climax):** The "Wait, what?" moment. The biggest twist or fact.
    # - **Scene 8-9 (The Mic Drop):** A final haunting thought or powerful conclusion.
    
    # ### OUTPUT FORMAT (Strict JSON):
    # [
    #     {{
    #         "id": 1,
    #         "text": "Deep beneath the Antarctic ice, something IMPOSSIBLE has just been detected.",
    #         "keywords": "glacier aerial drone cinematic",
    #         "mood": "ominous" 
    #     }},
    #     {{
    #         "id": 2,
    #         "text": "For centuries, maps showed this area as empty... they were wrong.",
    #         "keywords": "old map ancient paper table",
    #         "mood": "mystery"
    #     }}
    # ]
    # """
    

        # Unattended runs cannot recover from a single malformed reply, so retry.
        for attempt in range(3):
            try:
                response = _generate(prompt, json_mode=True)
            except Exception as error:
                print(f"   ⚠️ Remote script models unavailable ({error}). Using offline script fallback.")
                script_data = self._offline_script(topic, lang)
                try:
                    cache_root.mkdir(parents=True, exist_ok=True)
                    temporary = cache_file.with_suffix(".tmp")
                    temporary.write_text(json.dumps(script_data, ensure_ascii=False, indent=2), encoding="utf-8")
                    temporary.replace(cache_file)
                    print(f"   💾 Cached offline fallback: {cache_file}")
                except OSError as cache_error:
                    print(f"   ⚠️ Could not cache offline fallback: {cache_error}")
                return script_data

            # Clean the response to ensure it's valid JSON (sometimes AI adds markdown)
            clean_text = response.text.replace('```json', '').replace('```', '').strip()

            try:
                script_data = json.loads(clean_text)
            except json.JSONDecodeError:
                print(f"   ⚠️ Invalid JSON (attempt {attempt+1}/3). Raw output:")
                print(clean_text[:500])
                continue

            script_data = self._sanitize(script_data)
            if script_data:
                try:
                    cache_root.mkdir(parents=True, exist_ok=True)
                    temporary = cache_file.with_suffix(".tmp")
                    temporary.write_text(
                        json.dumps(script_data, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
                    temporary.replace(cache_file)
                    print(f"   💾 Cached script: {cache_file}")
                except OSError as cache_error:
                    print(f"   ⚠️ Could not save script cache: {cache_error}")
                return script_data
            print(f"   ⚠️ Script had no usable scenes (attempt {attempt+1}/3).")

        print("❌ Script generation failed after 3 attempts.")
        return None

    def generate_metadata(self, topic, script_data, lang="en"):
        """
        Writes the YouTube title, description and tags for a finished short.
        Falls back to the topic itself if the model misbehaves — a weak title is
        better than a failed upload.
        """
        narration = " ".join(scene['text'] for scene in script_data)

        metadata_language = {
            "en": "English",
            "pt-BR": "Brazilian Portuguese",
            "ar": "Modern Standard Arabic",
            "ar-TN": "Tunisian Arabic dialect",
        }.get(lang, "English")
        prompt = f"""
    Write YouTube Shorts metadata for this video in {metadata_language}.

    Topic: {topic}
    Narration: {narration}

    Rules:
    - Write the title, description and tags entirely in {metadata_language}.
    - "title": under 80 characters, curiosity-driven, no clickbait punctuation spam.
    - "description": 2-3 sentences summarizing the video, then a blank line, then "#Shorts".
    - "tags": 8-12 search keywords in {metadata_language}, no "#" prefix.

    Return ONLY strict JSON:
    {{"title": "...", "description": "...", "tags": ["...", "..."]}}
    """

        fallback = {
            "title": topic[:80],
            "description": f"{topic}\n\n#Shorts",
            "tags": [],
        }

        try:
            response = _generate(prompt, json_mode=True)
            clean_text = response.text.replace('```json', '').replace('```', '').strip()
            metadata = json.loads(clean_text)
        except Exception as e:
            print(f"   ⚠️ Metadata generation failed ({e}). Using the topic as the title.")
            return fallback

        if not isinstance(metadata, dict) or not str(metadata.get('title', '')).strip():
            print("   ⚠️ Metadata had no usable title. Using the topic as the title.")
            return fallback

        tags = metadata.get('tags') or []
        if not isinstance(tags, list):
            tags = []

        description = str(metadata.get('description', '')).strip() or fallback['description']
        if "#Shorts" not in description:
            description = f"{description}\n\n#Shorts"

        return {
            "title": str(metadata['title']).strip(),
            "description": description,
            "tags": [str(tag).strip() for tag in tags if str(tag).strip()],
        }

    @staticmethod
    def _sanitize(script_data):
        """
        Drops malformed scenes and renumbers ids so downstream modules can rely
        on 'id' and 'text' always being present.
        """
        if not isinstance(script_data, list):
            print(f"   ⚠️ Expected a list of scenes, got {type(script_data).__name__}.")
            return None

        scenes = []
        for raw in script_data:
            if not isinstance(raw, dict):
                continue
            text = str(raw.get('text', '')).strip()
            if not text:
                continue
            scene = dict(raw)
            scene['text'] = text
            scene['id'] = len(scenes) + 1
            scenes.append(scene)

        return scenes or None
        
# --- TESTING THE MODULE ---
if __name__ == "__main__":
    brain = ContentBrain()
    topic = brain.get_trending_topic()
    script = brain.generate_script(topic)
    
    # Save to file to verify
    with open("script.json", "w") as f:
        json.dump(script, f, indent=4)
        print("✅ Script saved to script.json")
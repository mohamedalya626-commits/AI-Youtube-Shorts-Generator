import asyncio
from pathlib import Path
import edge_tts
from mutagen.mp3 import MP3

OUT = Path(__file__).resolve().parent / "audio" / "episode_01_opening"
OUT.mkdir(parents=True, exist_ok=True)

SEGMENTS = [
    ("01_narrator_city.mp3", "ar-SA-ZariyahNeural",
     "في القرن السابع، كانت أسوار تشانغآن تخفي عالماً لا يشبه ما وراءها. في قلب دولة تانغ، كانت السلطة تُقاس بالقرب من العرش… وبالقدرة على البقاء."),
    ("02_narrator_wu.mp3", "ar-SA-ZariyahNeural",
     "هناك، بعيداً عن القصر، كانت فتاة تُدعى وو تشاو تستعدّ لعبور باب سيغيّر حياتها. لم تكن إمبراطورة… ولم يكن أحد يعرف ما الذي ستصبح عليه."),
    ("03_mother_dialogue.mp3", "ar-LB-LaylaNeural",
     "القصر عالمٌ قاسٍ يا ابنتي. لا أعرف إن كان سيترك لكِ طريقاً للعودة."),
    ("04_wu_dialogue.mp3", "ar-TN-ReemNeural",
     "إن كان عليّ أن أعبر بابه، فسأدخل وعيناي مفتوحتان."),
    ("05_narrator_palace_entry.mp3", "ar-SA-ZariyahNeural",
     "في عام ستمئة وسبعة وثلاثين، دخلت وو تشاو القصر الإمبراطوري في عهد الإمبراطور تايزونغ. كانت في الرابعة عشرة، وتحمل رتبة متواضعة… أمّا المستقبل، فكان لا يزال مجهولاً.")
]

async def main():
    manifest = []
    for filename, voice, text in SEGMENTS:
        path = OUT / filename
        communicate = edge_tts.Communicate(text, voice, rate="-5%", volume="+0%")
        await communicate.save(str(path))
        if not path.is_file() or path.stat().st_size < 1000:
            raise RuntimeError(f"Audio generation failed: {filename}")
        duration = MP3(str(path)).info.length
        manifest.append(f"{filename}\t{voice}\t{duration:.2f}s\t{path.stat().st_size} bytes")
    (OUT / "manifest.txt").write_text("\n".join(manifest), encoding="utf-8")
    print("\n".join(manifest))
    print(f"Audio segments generated: {len(manifest)}")

if __name__ == "__main__":
    asyncio.run(main())

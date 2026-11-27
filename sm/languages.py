"""Story languages. A story sets `"language": "en" | "es"` (default "en"); every engine supports both.

What depends on it: the default narrator voice and the voice check (edge-tts voices start with the language code),
whisper's word timing (sm/voice.py), the writer's instructions (sm/writer.py) and the speech-rate estimate.
Picture prompts (drama looks, locations, image, expressions) stay in English: the image models read English best.
"""
from __future__ import annotations

LANGUAGES = {
    "en": {"name": "English", "default_voice": "en-US-AndrewNeural", "words_per_sec": 2.6},
    "es": {"name": "Español", "default_voice": "es-MX-JorgeNeural", "words_per_sec": 2.8},
}

# edge-tts Spanish voices by country (female / male), for the writer and docs
ES_VOICES = {
    "Mexico": ("es-MX-DaliaNeural", "es-MX-JorgeNeural"), "Spain": ("es-ES-ElviraNeural", "es-ES-AlvaroNeural"),
    "Argentina": ("es-AR-ElenaNeural", "es-AR-TomasNeural"), "Colombia": ("es-CO-SalomeNeural", "es-CO-GonzaloNeural"),
    "Chile": ("es-CL-CatalinaNeural", "es-CL-LorenzoNeural"), "Peru": ("es-PE-CamilaNeural", "es-PE-AlexNeural"),
    "Venezuela": ("es-VE-PaolaNeural", "es-VE-SebastianNeural"), "Cuba": ("es-CU-BelkysNeural", "es-CU-ManuelNeural"),
    "Dominican Republic": ("es-DO-RamonaNeural", "es-DO-EmilioNeural"),
    "Puerto Rico": ("es-PR-KarinaNeural", "es-PR-VictorNeural"), "United States": ("es-US-PalomaNeural", "es-US-AlonsoNeural"),
    "Ecuador": ("es-EC-AndreaNeural", "es-EC-LuisNeural"), "Bolivia": ("es-BO-SofiaNeural", "es-BO-MarceloNeural"),
    "Uruguay": ("es-UY-ValentinaNeural", "es-UY-MateoNeural"), "Paraguay": ("es-PY-TaniaNeural", "es-PY-MarioNeural"),
    "Guatemala": ("es-GT-MartaNeural", "es-GT-AndresNeural"), "Honduras": ("es-HN-KarlaNeural", "es-HN-CarlosNeural"),
    "El Salvador": ("es-SV-LorenaNeural", "es-SV-RodrigoNeural"), "Nicaragua": ("es-NI-YolandaNeural", "es-NI-FedericoNeural"),
    "Costa Rica": ("es-CR-MariaNeural", "es-CR-JuanNeural"), "Panama": ("es-PA-MargaritaNeural", "es-PA-RobertoNeural"),
    "Equatorial Guinea": ("es-GQ-TeresaNeural", "es-GQ-JavierNeural"),
}


def of(story: dict) -> str:
    lang = story.get("language", "en")
    return lang if lang in LANGUAGES else "en"


def default_voice(story: dict) -> str:
    return LANGUAGES[of(story)]["default_voice"]


def writer_rule(lang: str) -> str:
    """Extra writer instructions for a non-English story ("" for English, so English prompts don't change)."""
    if lang != "es":
        return ""
    voices = "; ".join(f"{c}: {f} / {m}" for c, (f, m) in ES_VOICES.items())
    return f"""
LANGUAGE: Spanish. Set "language": "es". Write the title and EVERY spoken line in natural, everyday Spanish (the
variety of the country the story or speaker is from; neutral Latin American Spanish when unsure), with correct
accents and opening marks (¿ ¡). Keep all picture/scene descriptions (character "look"/"note", locations, scene,
"image", "expression", "action") in ENGLISH: the image models only read English. On-screen explainer "label" text
is in Spanish.
Voices must be Spanish edge-tts voices (they start with "es-"), the narrator "voice" too (e.g. "es-MX-JorgeNeural").
Pick each speaker's voice by the country they are from (female / male): {voices}.
"""

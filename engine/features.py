"""Compatibility features adapted from the local Selecta e881ffe analysis pipeline."""
from pathlib import Path
import base64, json
import numpy as np

KEY_PROFILE = "edmm"

KEY_NOTATION = "openkey"

GENRE_MODEL_JSON = "genre_discogs400-discogs-effnet-1.json"

VIBE_MODEL_JSON = "mtg_jamendo_moodtheme-discogs-effnet-1.json"

GENRE_LABEL_SEPARATOR = "---"

GENRE_MAX = 2

GENRE_MIN_PROB = 0.10

VIBE_MAX = 3

VIBE_MIN_PROB = 0.10

VIBE_WHITELIST = {
    "calm", "cool", "dark", "deep", "dream", "emotional", "energetic",
    "epic", "fast", "fun", "groovy", "happy", "heavy", "meditative",
    "melancholic", "melodic", "party", "powerful", "relaxing", "retro",
    "romantic", "sad", "sexy", "slow", "soft", "space", "summer",
    "upbeat", "uplifting",
}

TAG_SEPARATOR = "|"

NOTE_PC = {
    "C": 0, "B#": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3,
    "E": 4, "Fb": 4, "F": 5, "E#": 5, "F#": 6, "Gb": 6, "G": 7,
    "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11, "Cb": 11,
}

def note_to_camelot(tonic: str, scale: str) -> str:
    """Notenname + Modus (Essentia-Ausgabe, z.B. 'A'/'minor') -> Camelot-Code
    ('8A'). Anker: C-Dur = 8B, A-Moll = 8A; +1 auf dem Rad = Quinte hoch.
    Leerer String, wenn der Notenname unbekannt ist."""
    pc = NOTE_PC.get(tonic.strip())
    if pc is None or scale not in ("major", "minor"):
        return ""
    if scale == "minor":
        pc = (pc + 3) % 12  # Parallel-Dur bestimmt die Rad-Position
    num = ((pc * 7) % 12 + 7) % 12 + 1
    return f"{num}{'A' if scale == 'minor' else 'B'}"

def note_to_openkey(tonic: str, scale: str) -> str:
    """Wie note_to_camelot, aber Open-Key-Notation ('1m'/'1d'; Anker:
    C-Dur = 1d, A-Moll = 1m -- das Rad ist gegenueber Camelot um 7
    Positionen verschoben)."""
    camelot = note_to_camelot(tonic, scale)
    if not camelot:
        return ""
    num = (int(camelot[:-1]) - 8) % 12 + 1
    return f"{num}{'m' if scale == 'minor' else 'd'}"

def encode_embedding(vector) -> str:
    arr = np.asarray(vector, dtype=np.float32)
    return base64.b64encode(arr.tobytes()).decode("ascii")

def _parse_release(raw: str) -> str:
    """ID3-Datumstext -> gespeicherte Form: "yyyy", "yyyy-mm" oder "yyyy-mm-dd".
    Alles Unplausible (leer, kein 4-stelliges Jahr, Monat ausserhalb 1-12)
    faellt auf die naechstgroebere Stufe bzw. auf "" zurueck."""
    parts = (raw or "").strip().replace("/", "-").split("-")
    if not parts or not (parts[0].isdigit() and len(parts[0]) == 4):
        return ""
    out = parts[0]
    if len(parts) > 1 and parts[1].isdigit() and 1 <= int(parts[1]) <= 12:
        out += f"-{int(parts[1]):02d}"
        if len(parts) > 2 and parts[2].isdigit() and 1 <= int(parts[2]) <= 31:
            out += f"-{int(parts[2]):02d}"
    return out

def read_existing_tags(filepath: Path) -> dict:
    """Liest vorhandene Artist/Titel/BPM/Key-Tags (z.B. von Rekordbox gesetzt)
    in die CSV, damit die Suche spaeter keine Audiodateien oeffnen muss."""
    info = {"artist": "", "title": filepath.stem, "bpm": "", "key": "", "year": ""}
    if filepath.suffix.lower() != ".mp3":
        return info
    try:
        from mutagen.id3 import ID3
        tags = ID3(str(filepath))
        if "TPE1" in tags:
            info["artist"] = str(tags["TPE1"].text[0])
        if "TIT2" in tags:
            info["title"] = str(tags["TIT2"].text[0])
        if "TBPM" in tags:
            info["bpm"] = str(tags["TBPM"].text[0])
        if "TKEY" in tags:
            info["key"] = str(tags["TKEY"].text[0])
        # TDRC (ID3v2.4) bzw. von mutagen dorthin gemappte v2.3-TYER.
        # Gespeichert wird der Tag-Wert so genau, wie er da steht ("2026-03-27",
        # "2026-03" oder nur "2026") -- der Monat interessiert beim Auflegen
        # neuer Releases, und ISO-Praefixe sortieren sich als String korrekt.
        # Gerendert wird daraus mm/yyyy, siehe format_release().
        if "TDRC" in tags and tags["TDRC"].text:
            info["year"] = _parse_release(str(tags["TDRC"].text[0]))
    except Exception:
        pass
    return info

def load_model_labels(models_dir: Path, json_filename: str) -> list[str]:
    """Klassennamen aus der Metadata-JSON eines Essentia-Modells."""
    with open(models_dir / json_filename, encoding="utf-8") as f:
        return json.load(f)["classes"]

def pick_genres(probs, labels: list[str]) -> str:
    """Anzeigefertiger Genre-String aus den Discogs400-Wahrscheinlichkeiten.

    Top-1 immer (damit 'genres' nach einer Analyse nie leer ist), weitere
    Styles nur ueber der Schwelle, maximal GENRE_MAX. Der Discogs-Parent
    ('Electronic---Acid House') wird abgeschnitten -- in einer DJ-Library
    traegt er keine Information."""
    order = sorted(range(len(labels)), key=lambda i: -float(probs[i]))
    picked = []
    for rank, i in enumerate(order[:GENRE_MAX]):
        if rank > 0 and float(probs[i]) < GENRE_MIN_PROB:
            break
        name = labels[i].split(GENRE_LABEL_SEPARATOR)[-1]
        if name not in picked:
            picked.append(name)
    return TAG_SEPARATOR.join(picked)

def pick_vibes(probs, labels: list[str]) -> str:
    """Vibe-Tags aus den Jamendo-Mood/Theme-Aktivierungen: nur Whitelist,
    nur ueber der Schwelle, maximal VIBE_MAX, staerkste zuerst. Darf leer
    sein -- nicht jeder Track hat einen klaren Vibe."""
    scored = [
        (float(probs[i]), label)
        for i, label in enumerate(labels)
        if label in VIBE_WHITELIST and float(probs[i]) >= VIBE_MIN_PROB
    ]
    scored.sort(key=lambda pair: -pair[0])
    return TAG_SEPARATOR.join(label for _, label in scored[:VIBE_MAX])

class EssentiaAnalyzer:
    def __init__(self, models_dir: Path):
        from essentia.standard import (
            MonoLoader,
            TensorflowPredictEffnetDiscogs,
            TensorflowPredictMusiCNN,
            TensorflowPredict2D,
        )
        import essentia

        essentia.log.warningActive = False
        essentia.log.infoActive = False

        self.MonoLoader = MonoLoader
        m = lambda name: str(models_dir / name)  # noqa: E731

        self.effnet_embedding = TensorflowPredictEffnetDiscogs(graphFilename=m("discogs-effnet-bs64-1.pb"), output="PartitionedCall:1")
        self.track_embedding = TensorflowPredictEffnetDiscogs(graphFilename=m("discogs_track_embeddings-effnet-bs64-1.pb"), output="PartitionedCall:0")
        self.musicnn_embedding = TensorflowPredictMusiCNN(graphFilename=m("msd-musicnn-1.pb"), output="model/dense/BiasAdd")

        self.mood_aggressive = TensorflowPredict2D(graphFilename=m("mood_aggressive-discogs-effnet-1.pb"), output="model/Softmax")
        self.mood_happy = TensorflowPredict2D(graphFilename=m("mood_happy-discogs-effnet-1.pb"), output="model/Softmax")
        self.mood_sad = TensorflowPredict2D(graphFilename=m("mood_sad-discogs-effnet-1.pb"), output="model/Softmax")
        self.mood_relaxed = TensorflowPredict2D(graphFilename=m("mood_relaxed-discogs-effnet-1.pb"), output="model/Softmax")
        self.mood_party = TensorflowPredict2D(graphFilename=m("mood_party-discogs-effnet-1.pb"), output="model/Softmax")
        self.danceability = TensorflowPredict2D(graphFilename=m("danceability-discogs-effnet-1.pb"), output="model/Softmax")
        self.approachability = TensorflowPredict2D(graphFilename=m("approachability_regression-discogs-effnet-1.pb"), output="model/Identity")
        self.engagement = TensorflowPredict2D(graphFilename=m("engagement_regression-discogs-effnet-1.pb"), output="model/Identity")
        self.arousal_valence = TensorflowPredict2D(graphFilename=m("deam-msd-musicnn-2.pb"), output="model/Identity")

        # Genre/Vibe-Heads. genre_discogs400 ist anders exportiert als die
        # uebrigen Heads und braucht explizite Input-/Output-Knoten.
        self.genre = TensorflowPredict2D(
            graphFilename=m("genre_discogs400-discogs-effnet-1.pb"),
            input="serving_default_model_Placeholder",
            output="PartitionedCall:0",
        )
        self.moodtheme = TensorflowPredict2D(graphFilename=m("mtg_jamendo_moodtheme-discogs-effnet-1.pb"), output="model/Sigmoid")
        self.genre_labels = load_model_labels(models_dir, GENRE_MODEL_JSON)
        self.vibe_labels = load_model_labels(models_dir, VIBE_MODEL_JSON)

    # Etappen der Voll-Analyse -- Reihenfolge und Anzahl muessen zu den
    # stage()-Aufrufen in analyze() passen. Ein echter Sub-Fortschritt ist
    # nicht moeglich (TensorFlow meldet innerhalb eines Forward-Pass nichts),
    # aber die Etappengrenzen sind ehrlich und ticken sichtbar durch.
    STAGES = [
        "decoding audio (16 kHz)",
        "EffNet embedding (base for mood/genre)",
        "similarity embedding (discogs_track)",
        "MusiCNN embedding (base for arousal)",
        "evaluating mood/arousal heads",
        "deriving genre & vibe tags",
    ]

    def analyze(self, filepath: Path, stage=None) -> dict:
        """stage(step, steps, label) wird an jeder Etappengrenze gerufen --
        fuer die Live-Statuszeile im AnalyzeModal."""
        def at(step):
            if stage:
                stage(step, len(self.STAGES), self.STAGES[step - 1])

        at(1)
        audio = self.MonoLoader(filename=str(filepath), sampleRate=16000, resampleQuality=4)()

        at(2)
        effnet_emb = self.effnet_embedding(audio)
        at(3)
        track_emb = self.track_embedding(audio)
        at(4)
        musicnn_emb = self.musicnn_embedding(audio)

        at(5)
        agg = self.mood_aggressive(effnet_emb).mean(axis=0)[0]
        happy = self.mood_happy(effnet_emb).mean(axis=0)[0]
        sad = self.mood_sad(effnet_emb).mean(axis=0)[0]
        relaxed = self.mood_relaxed(effnet_emb).mean(axis=0)[0]
        party = self.mood_party(effnet_emb).mean(axis=0)[0]
        dance = self.danceability(effnet_emb).mean(axis=0)[0]
        approach = self.approachability(effnet_emb).mean(axis=0)[0]
        engage = self.engagement(effnet_emb).mean(axis=0)[0]
        av = self.arousal_valence(musicnn_emb).mean(axis=0)
        at(6)
        genre_probs = self.genre(effnet_emb).mean(axis=0)
        vibe_probs = self.moodtheme(effnet_emb).mean(axis=0)

        valence, arousal = float(av[0]), float(av[1])

        return {
            "genres": pick_genres(genre_probs, self.genre_labels),
            "vibes": pick_vibes(vibe_probs, self.vibe_labels),
            "aggressive": round(float(agg), 4),
            "happy": round(float(happy), 4),
            "sad": round(float(sad), 4),
            "relaxed": round(float(relaxed), 4),
            "party": round(float(party), 4),
            "danceable": round(float(dance), 4),
            "approachability": round(float(approach), 4),
            "engagement": round(float(engage), 4),
            "arousal": round(arousal, 3),
            "valence": round(valence, 3),
            "embedding": encode_embedding(track_emb.mean(axis=0)),
            "effnet_embedding": encode_embedding(effnet_emb.mean(axis=0)),
        }

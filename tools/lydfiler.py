#!/usr/bin/env python3
"""Make the recorded Norwegian voice: one MP3 per word, animal sound and fixed phrase.

Writes lyd/<slug>.mp3 and data/lyd.json ({normalised phrase: "lyd/<slug>.mp3"}).
js/speech.js plays these instead of the device voice, and builds sentences
from them (longest phrase first). Anything not covered falls back to the device voice.

Needs Piper (pip install piper-tts, in a venv) and ffmpeg. The voice is
no_NO-talesyntese-medium from rhasspy/piper-voices (model MIT, trained on the
CC0 Talesyntese dataset from Språkbanken, Nasjonalbiblioteket):
  https://huggingface.co/rhasspy/piper-voices/tree/main/no/no_NO/talesyntese/medium

Run:  <venv>/bin/python tools/lydfiler.py <path to no_NO-talesyntese-medium.onnx>
"""
import json, os, re, subprocess, sys, tempfile, wave

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

# Phrases the app says besides the symbol words (js/dagtavle-vis.js, js/firstthen.js, js/settingsui.js).
FASTE = ["nå", "så", "først", "ferdig med", "dagen er ferdig", "hei, dette er Snakkebrett"]


def norm(text):
    """Must match norm() in js/speech.js."""
    return re.sub(r"\s+", " ", re.sub(r"[.,:;!?«»\"()]", " ", text.lower())).strip()


def slug(text):
    t = norm(text)
    for a, b in (("æ", "ae"), ("ø", "o"), ("å", "a")):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-") or "x"


def peak_db(path):
    """Loudest sample in dBFS (ffmpeg volumedetect)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True, check=True)
    m = re.search(r"max_volume: (-?[\d.]+) dB", r.stderr)
    return float(m.group(1)) if m else 0.0


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    try:  # only needed here; the package was renamed in piper 1.9
        from piper_tts import PiperVoice, SynthesisConfig
    except ImportError:
        from piper import PiperVoice, SynthesisConfig

    voice = PiperVoice.load(sys.argv[1])
    # 15 % slower than normal: easier for young children to hear each sound.
    # noise values are the model card's defaults (steady, not "wobbly").
    syn = SynthesisConfig(length_scale=1.15, noise_scale=0.5, noise_w_scale=0.333)
    std = json.load(open(os.path.join(ROOT, "data", "standard.json"), encoding="utf-8"))

    texts = {}  # normalised -> text to speak
    for s in std["symbols"].values():
        label = s["label"]
        texts.setdefault(norm(label), label)
        if s.get("sound"):
            t = f"{label}. {s['sound']}."
            texts.setdefault(norm(t), t)
    for t in FASTE:
        texts.setdefault(norm(t), t)

    out_dir = os.path.join(ROOT, "lyd")
    os.makedirs(out_dir, exist_ok=True)
    for f in os.listdir(out_dir):
        if f.endswith(".mp3"):
            os.remove(os.path.join(out_dir, f))
    mapping, used = {}, set()
    with tempfile.TemporaryDirectory() as tmp:
        for key in sorted(texts):
            name = slug(key)
            while name in used:
                name += "-2"
            used.add(name)
            wav = os.path.join(tmp, name + ".wav")
            with wave.open(wav, "wb") as w:
                voice.synthesize_wav(texts[key], w, syn_config=syn)
            mp3 = os.path.join(out_dir, name + ".mp3")
            # remove rumble, trim silence gently at both ends and leave 40 ms so word onsets
            # and endings are never cut, then bring every clip to the same peak level
            trim = ("highpass=f=70,"
                    "silenceremove=start_periods=1:start_threshold=-55dB,areverse,"
                    "silenceremove=start_periods=1:start_threshold=-55dB,areverse,"
                    "adelay=40,apad=pad_dur=0.04")
            clean = os.path.join(tmp, name + "-c.wav")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wav, "-af", trim, clean], check=True)
            gain = -1.0 - peak_db(clean)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", clean, "-af", f"volume={gain:.2f}dB",
                            "-ac", "1", "-b:a", "96k", mp3], check=True)
            mapping[key] = f"lyd/{name}.mp3"
    with open(os.path.join(ROOT, "data", "lyd.json"), "w", encoding="utf-8") as f:
        json.dump(mapping, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    print(len(mapping), "lydfiler")


if __name__ == "__main__":
    main()

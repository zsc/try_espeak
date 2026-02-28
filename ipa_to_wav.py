#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from typing import Iterable, List, Optional


def contains_han(text: str) -> bool:
    return re.search(r"[\u4e00-\u9fff]", text) is not None


def normalize_inline_space(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def collapse_repeated_vowels(text: str) -> str:
    vowels = "aeiouyɪʊəæʌɑɔɜɝɚ"
    return re.sub(rf"([{re.escape(vowels)}])\1+", r"\1", text)


def convert_ipa_to_espeak_mnemonic(ipa_text: str) -> str:
    # Rough IPA -> eSpeak phoneme mnemonic conversion, tuned for the user's examples.
    text = ipa_text

    # Strip superscript digits (tone marks like ³⁴ etc).
    text = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]", "", text)

    # Normalize exaggerated vowels like həə / loooo / ʊʊʊ.
    text = collapse_repeated_vowels(text)

    # Common affricates/diphthongs.
    text = text.replace("tʃ", "tS")
    text = text.replace("dʒ", "dZ")
    text = text.replace("oʊ", "oU")
    text = text.replace("əʊ", "oU")
    text = text.replace("aɪ", "aI")
    text = text.replace("eɪ", "eI")
    text = text.replace("aʊ", "aU")
    text = text.replace("ɔɪ", "OI")

    # Stress markers.
    text = text.replace("ˌ", ",")
    text = text.replace("ˈ", "'")

    # Segment/phoneme mapping.
    replacements = [
        ("ɝ", "3:"),
        ("ɚ", "@r"),
        ("ɜ", "3"),
        ("ɪ", "I"),
        ("ʊ", "U"),
        ("ə", "@"),
        ("æ", "a"),
        ("ʌ", "V"),
        ("ɑ", "A"),
        ("ɔ", "O"),
        ("ɹ", "r"),
        ("ɡ", "g"),
        ("ð", "D"),
        ("θ", "T"),
        ("ʃ", "S"),
        ("ʒ", "Z"),
        ("ŋ", "N"),
        ("ɲ", "J"),
        ("ɕ", "s"),
        ("ʔ", "?"),
    ]
    for src, dst in replacements:
        text = text.replace(src, dst)

    return text


def convert_zh_to_pinyin_tone3(zh_text: str) -> str:
    try:
        from pypinyin import Style, pinyin  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(f"Missing dependency pypinyin: {exc}") from exc

    punct_map = {
        "，": ",",
        "。": ".",
        "！": "!",
        "？": "?",
        "；": ";",
        "：": ":",
        "、": ",",
    }

    tokens: List[str] = []
    for item in pinyin(zh_text, style=Style.TONE3, neutral_tone_with_five=True, strict=False):
        syllable = item[0]
        tokens.append(punct_map.get(syllable, syllable))
    return " ".join(tokens)


def run(cmd: List[str], *, capture_stdout: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        check=True,
        text=True,
        stdout=subprocess.PIPE if capture_stdout else None,
        stderr=subprocess.PIPE if capture_stdout else None,
    )


def espeak_ipa_for_pinyin(pinyin_text: str) -> str:
    cp = run(["espeak-ng", "-q", "--ipa", "-v", "cmn-latn-pinyin", pinyin_text], capture_stdout=True)
    return normalize_inline_space(cp.stdout or "")


def ensure_wav_at_path(expected_path: str) -> None:
    # On some installs, espeak-ng may ignore the directory component for -w and write to CWD.
    if os.path.exists(expected_path):
        return
    basename = os.path.basename(expected_path)
    if os.path.exists(basename):
        os.replace(basename, expected_path)


@dataclass(frozen=True)
class RenderedItem:
    index: int
    input_text: str
    wav_path: str
    pinyin: Optional[str] = None
    ipa: Optional[str] = None
    mnemonic: Optional[str] = None


def synthesize_sentence(sentence: str, index: int, out_dir: str) -> RenderedItem:
    out_path = os.path.join(out_dir, f"espeak_ipa_sentence_{index}.wav")

    if contains_han(sentence):
        pinyin_line = convert_zh_to_pinyin_tone3(sentence)
        ipa_line = espeak_ipa_for_pinyin(pinyin_line)
        run(["espeak-ng", "-v", "cmn-latn-pinyin", "-w", out_path, pinyin_line])
        ensure_wav_at_path(out_path)
        return RenderedItem(index=index, input_text=sentence, wav_path=out_path, pinyin=pinyin_line, ipa=ipa_line)

    mnemonic = convert_ipa_to_espeak_mnemonic(sentence)
    run(["espeak-ng", "-v", "en", "-w", out_path, f"[[{mnemonic}]]"])
    ensure_wav_at_path(out_path)
    return RenderedItem(index=index, input_text=sentence, wav_path=out_path, mnemonic=mnemonic)


def iter_input_sentences(argv_sentences: List[str]) -> List[str]:
    if argv_sentences:
        return argv_sentences
    lines = [line.rstrip("\n") for line in sys.stdin.readlines()]
    return lines


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Convert IPA or Chinese sentences to espeak-ng wavs in /tmp.")
    parser.add_argument("sentences", nargs="*", help="Sentence(s): IPA (English) or Chinese text (Han).")
    parser.add_argument("--out-dir", default="/tmp", help="Output directory for WAV files (default: /tmp).")
    args = parser.parse_args(argv)

    out_dir = args.out_dir
    os.makedirs(out_dir, exist_ok=True)

    inputs = [normalize_inline_space(s) for s in iter_input_sentences(args.sentences)]
    inputs = [s for s in inputs if s]
    if not inputs:
        parser.print_usage(sys.stderr)
        return 1

    index = 1
    for sentence in inputs:
        item = synthesize_sentence(sentence, index=index, out_dir=out_dir)
        if item.pinyin is not None:
            print(f"[{item.index}] Text: {item.input_text}")
            print(f"[{item.index}] Pinyin(TONE3): {item.pinyin}")
            print(f"[{item.index}] IPA: {item.ipa}")
        else:
            print(f"[{item.index}] IPA: {item.input_text}")
            print(f"[{item.index}] eSpeak mnemonic: {item.mnemonic}")
        print(f"[{item.index}] WAV: {item.wav_path}")
        print()
        index += 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())


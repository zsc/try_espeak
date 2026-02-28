#!/usr/bin/env bash
set -euo pipefail

if [[ $# -eq 0 ]]; then
  mapfile -t INPUT_LINES
else
  INPUT_LINES=("$@")
fi

if [[ ${#INPUT_LINES[@]} -eq 0 ]]; then
  echo "Usage: $0 \"<ipa sentence 1>\" \"<ipa sentence 2>\" ..." >&2
  echo "   or: printf '%s\n' '<ipa sentence>' | $0" >&2
  exit 1
fi

contains_han() {
  local text="$1"
  perl -CSDA -Mutf8 -e 'exit(($ARGV[0] =~ /\p{Han}/) ? 0 : 1)' "$text"
}

normalize_inline_space() {
  tr '\n' ' ' | sed 's/[[:space:]]\+/ /g; s/^ //; s/ $//'
}

convert_zh_to_pinyin_tone3() {
  local zh_text="$1"
  python3 - "$zh_text" <<'PY'
import sys

try:
    from pypinyin import Style, pinyin
except Exception as exc:
    print(f"Missing dependency pypinyin: {exc}", file=sys.stderr)
    raise SystemExit(2)

text = sys.argv[1]
punct_map = {
    "，": ",",
    "。": ".",
    "！": "!",
    "？": "?",
    "；": ";",
    "：": ":",
    "、": ",",
}

tokens = []
for item in pinyin(text, style=Style.TONE3, neutral_tone_with_five=True, strict=False):
    syllable = item[0]
    tokens.append(punct_map.get(syllable, syllable))

print(" ".join(tokens))
PY
}

convert_ipa_to_espeak_mnemonic() {
  local ipa_text="$1"

  printf '%s' "$ipa_text" | perl -CSDA -Mutf8 -pe '
    s/[⁰¹²³⁴⁵⁶⁷⁸⁹]//g;
    s/([aeiouyɪʊəæʌɑɔɜɝɚ])\1+/$1/g;

    s/tʃ/tS/g;
    s/dʒ/dZ/g;
    s/oʊ/oU/g;
    s/əʊ/oU/g;
    s/aɪ/aI/g;
    s/eɪ/eI/g;
    s/aʊ/aU/g;
    s/ɔɪ/OI/g;

    s/ˌ/,/g;
    s/ˈ/'"'"'/g;

    s/ɝ/3:/g;
    s/ɚ/@r/g;
    s/ɜ/3/g;
    s/ɪ/I/g;
    s/ʊ/U/g;
    s/ə/@/g;
    s/æ/a/g;
    s/ʌ/V/g;
    s/ɑ/A/g;
    s/ɔ/O/g;
    s/ɹ/r/g;
    s/ɡ/g/g;
    s/ð/D/g;
    s/θ/T/g;
    s/ʃ/S/g;
    s/ʒ/Z/g;
    s/ŋ/N/g;
    s/ɲ/J/g;
    s/ɕ/s/g;
    s/ɦ/ɦ/g;
    s/ʔ/?/g;
  '
}

index=1
for ipa_sentence in "${INPUT_LINES[@]}"; do
  trimmed="$(printf '%s' "$ipa_sentence" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
  [[ -z "$trimmed" ]] && continue

  output_wav="/tmp/espeak_ipa_sentence_${index}.wav"
  output_basename="$(basename "$output_wav")"

  if contains_han "$trimmed"; then
    pinyin_line="$(convert_zh_to_pinyin_tone3 "$trimmed")"
    ipa_line="$(espeak-ng -q --ipa -v cmn-latn-pinyin "$pinyin_line" | normalize_inline_space)"
    espeak-ng -v cmn-latn-pinyin -w "$output_wav" "$pinyin_line"

    if [[ ! -f "$output_wav" && -f "$output_basename" ]]; then
      mv "$output_basename" "$output_wav"
    fi

    echo "[$index] Text: $trimmed"
    echo "[$index] Pinyin(TONE3): $pinyin_line"
    echo "[$index] IPA: $ipa_line"
  else
    mnemonic="$(convert_ipa_to_espeak_mnemonic "$trimmed")"
    espeak-ng -v en -w "$output_wav" "[[$mnemonic]]"

    if [[ ! -f "$output_wav" && -f "$output_basename" ]]; then
      mv "$output_basename" "$output_wav"
    fi

    echo "[$index] IPA: $trimmed"
    echo "[$index] eSpeak mnemonic: $mnemonic"
  fi

  echo "[$index] WAV: $output_wav"
  echo

  index=$((index + 1))
done

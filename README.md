# try_espeak

这个目录记录了把“自定义 IPA/中文句子”喂给 eSpeak-NG 并生成 wav 的一些经验和脚本。

## 结论速记

- eSpeak-NG 有两套“发音符号”：
  - `--ipa`：输出标准 IPA（仅用于查看/对照）。
  - `-x`：输出 eSpeak-NG 的 phoneme mnemonics（助记符标记）。
- **`[[...]]` 里输入的是 mnemonics，不是标准 IPA**。把标准 IPA 直接塞进 `[[...]]` 往往不会按预期解析。
- 中文更稳定的链路是：**汉字 -> 拼音(TONE3) -> `cmn-latn-pinyin`**，再用该 voice 合成 wav。
- 某些环境下 `espeak-ng -w /tmp/a.wav ...` 可能把文件写到当前目录 `./a.wav`；脚本已做兜底搬运到 `/tmp`。

## 常用命令（手动验证）

查看版本与 voice：

```bash
espeak-ng --version
espeak-ng --voices
espeak-ng --voices=zh
```

把“文本”转成 eSpeak 助记符/IPA：

```bash
espeak-ng -q -x "hello world"
espeak-ng -q --ipa "hello world"
```

把“助记符”直接合成（注意 `[[...]]`）：

```bash
espeak-ng -v en -w /tmp/hello.wav "[[h@l'oU w'3:ld]]"
```

中文建议走拼音 voice：

```bash
espeak-ng -q --ipa -v cmn-latn-pinyin "yi3 zhi2 xing2 ni3 gei3 de5 liang3 ju4"
espeak-ng -v cmn-latn-pinyin -w /tmp/zh.wav "yi3 zhi2 xing2 ni3 gei3 de5 liang3 ju4"
```

## 脚本

### `ipa_to_wav.py`

依赖：

- `espeak-ng`
- `python3`
- `pypinyin`（用于汉字转拼音）

用法（参数多句）：

```bash
python3 ipa_to_wav.py "həəˈlooooʊʊʊʊ wɝɝɝɝɝɝld" "已执行你给的两句，转换结果分别是生成文件"
```

用法（stdin 多行）：

```bash
printf '%s\n' "həəˈlooooʊʊʊʊ wɝɝɝɝɝɝld" "已执行你给的两句，转换结果分别是生成文件" | python3 ipa_to_wav.py
```

行为说明：

- 如果输入包含汉字：
  - 先用 `pypinyin` 转拼音（TONE3）。
  - 用 `espeak-ng -v cmn-latn-pinyin` 合成 wav。
  - 同时打印该拼音对应的 IPA（用 `--ipa` 生成，便于对照）。
- 否则当作英文 IPA：
  - 做简单归一化（例如把夸张的重复元音压缩、去掉上标数字）。
  - 进行一小撮 IPA -> mnemonics 的映射（覆盖本次用例中的常见符号）。
  - 用 `[[mnemonics]]` 的方式交给 `espeak-ng -v en` 合成 wav。

输出文件命名：

- `/tmp/espeak_ipa_sentence_1.wav`
- `/tmp/espeak_ipa_sentence_2.wav`
- ...

### `ipa_to_wav.sh`

Bash 版本脚本，逻辑与 `ipa_to_wav.py` 类似；保留作对照/快速跑通用。

## 已知限制

- `ipa_to_wav.py` 里的“英文 IPA -> mnemonics”转换是启发式规则，并不覆盖完整 IPA；遇到更复杂的 IPA 可能需要补映射。
- 若追求稳定一致的英语发音，最省心的方式通常是直接输入英文文本，让 eSpeak-NG 自己做字典与规则转换，再用 `-x/--ipa` 对照检查。


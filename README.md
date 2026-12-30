# grok-bazi-match

**Zodiac & Bazi Compatibility Matching + Professional Paipan Engine**
**星座与八字兼容度匹配 & 专业排盘引擎**

A zero-dependency, pure Python 3 standard-library engine that combines deterministic **Western Zodiac** & **Chinese Bazi (八字)** compatibility scoring, professional **Single-Person Bazi Paipan (单人排盘)**, first-class **Bazi / Zi Wei Dou Shu (紫微斗数)** chart import, and multi-provider LLM narrative analysis (**Grok**, **Gemini**, **Groq**, **Zhipu**, **Ollama**, and offline `demo`).

Built as an open-source project for **Grok for Builders**.

---

## Features / 核心特性

- **Zero External Dependencies / 零第三方依赖**: Runs out of the box with Python 3 standard library on Windows, macOS, and Linux (no `pip install`).
- **Dual-Person Compatibility Engine / 双人合盘兼容度引擎**:
  - **Western Zodiac (星座)**: 12 signs (English & Chinese), 4 Elements (火/土/风/水), 3 Modalities (基本/固定/变动), angular aspects (合相/半六合/六合/刑克/三合/梅花相/对冲) → self-contained 0–100 score, element/modality synergy, strengths, watchouts, and advice. No AI call required.
  - **Chinese Bazi charts (八字排盘)**: side-by-side Four Pillars with color-coded Five Elements, 天干/地支, 十神, 地支藏干, 纳音, Day Master summary, and Five-Element bars.
  - **Cross-chart interactions**: 天干五合/相冲, 地支六合/三合/六冲/相刑/相害 with pillar-level badges.
  - **AI Bazi verdict (是否合适)**: the suitability answer is produced by Grok or another configured OpenAI-compatible / Gemini / Ollama provider from the complete structured charts. Rule-level scores are never presented as the AI verdict. If no API key is configured, charts and Zodiac compatibility still display, with a prompt to configure the key.
- **Single-Person Professional Paipan / 单人专业八字排盘**:
  - **True Solar Time (真太阳时)**: Global calculation from birth longitude, timezone meridian, and the Spencer/NOAA Equation of Time. 平太阳时 = 标准时间 + (经度 − 时区中央经线) × 4 分钟; 真太阳时 = 平太阳时 + 均时差. Built-in offline catalog of 300+ Chinese prefecture-level cities (including all 16 Shandong cities) plus 50+ world cities, searchable by Chinese name, province, or pinyin, plus custom `--lon` and `--tz`.
  - **Daylight Saving Time (夏令时, `--dst`)**: Subtracts 1 hour before solar-time calculation. Mainland China 1986–1991 DST is applied automatically for China cities.
  - **Late Zi-Hour Rule (晚子时, `--late-zi`)**: Supports `next_day` (default, 23:00–23:59 advances Day Pillar) or `same_day`.
  - **Simple / Standard / Pro Display Mode (`--mode simple|standard|pro`)**: professional mode shows the traditional four-pillar vertical table (十神、天干、地支、藏干、纳音、空亡、长生、神煞), plus 胎元、命宫、节气、起运交运、大运流年 and 袁天罡称骨.
  - **Minute-level 节气**: month/year pillars follow exact 节 timestamps; 起运 uses 阳男阴女顺排、阴男阳女逆排.
- **3-Step Chart → AI Pipeline / 三步法命盘解读**:
  1. Generate a verified Bazi chart with the built-in paipan engine, **or** import plain-text / Markdown / JSON exports from professional apps.
  2. Normalize into an AI-ready structured text block + JSON with validation warnings.
  3. Send the structured chart to any configured provider with a chart-anchored prompt that forbids recalculation.
- **First-class Bazi and Zi Wei Dou Shu**:
  - **Bazi**: Four Pillars, Day Master, Hidden Stems, Ten Gods, Nayin, Five Elements, True Solar / DST / Late-Zi metadata, and Luck Pillars (大运) when present.
  - **Zi Wei Dou Shu**: 12 palaces (命宫、兄弟、夫妻、子女、财帛、疾厄、迁移、交友/奴仆、官禄、田宅、福德、父母), earthly branches, 身宫, 五行局, major / lucky / sha / misc stars, brightness, 生年/大限/流年四化, and 对宫 / 三方四正 cross-references.
- **Pluggable import adapters**: automatic format detection for 星阙 Horosa (`horosa-ai-export/2`), 文墨天机, 问真八字, 星雀/星鹊, Markdown tables, JSON, and generic palace-block / Bazi text.
- **CLI + Local Web UI**: Use `match.py` from the terminal or launch `server.py` for a clean offline-ready single-page web app at `http://127.0.0.1:8787`.
- **Multi-Provider AI Narratives**: Built for **Grok API (`XAI_API_KEY`)** with first-class support for **Gemini** (including custom `GEMINI_BASE_URL` relays), **Groq**, **Zhipu**, **Ollama**, and zero-key `--provider demo`.

---

## Project Structure / 仓库结构

```text
grok-bazi-match/
├── README.md
├── LICENSE
├── .gitignore
├── .env.example
├── requirements.txt
├── match.py                         # CLI entry point (match, paipan, 3-step pipeline)
├── server.py                        # Zero-dep local Web UI + JSON API server
├── web/
│   └── index.html                   # Responsive bilingual single-page UI
├── src/grok_bazi/
│   ├── __init__.py
│   ├── engine.py                    # Deterministic Zodiac & Bazi compatibility engine
│   ├── compat.py                    # Detailed dual charts, cross-chart interactions, AI payload
│   ├── paipan.py                    # Single-person Paipan (True Solar, DST, Late Zi, Pro mode)
│   ├── cities.py                    # Offline city catalog + Chinese/pinyin/province search
│   ├── zhenyi/                      # ZHENYI / Mingli-AI blind-school judgment bridge (MIT)
│   ├── solar_terms.py               # Minute-level 节气 from 寿星天文历 solar longitude
│   ├── paipan_details.py            # 空亡、长生、胎元、命宫、神煞、大运流年
│   ├── chenggu.py                   # 袁天罡称骨重量与评语
│   ├── chart_vocab.py               # Shared Bazi / Zi Wei vocabulary and aliases
│   ├── chart_import.py              # Public import API + automatic adapter detection
│   ├── chart_struct.py              # AI-ready structured text / JSON exporter
│   ├── adapters/                    # Pluggable import adapters + built-in engine registry
│   ├── providers.py                 # Grok / Gemini / Groq / Zhipu / Ollama / demo narratives
│   └── cli.py                       # CLI argument parsing & Markdown/JSON formatting
├── examples/
│   ├── sample_match_report.md
│   ├── sample_paipan_pro.md
│   ├── sample_bazi_export.txt       # 问真八字-style Bazi export
│   ├── sample_ziwei_export.txt      # 文墨天机-style 12-palace export
│   ├── horosa_bazi_export.txt       # 星阙 Horosa horosa-ai-export/2 Bazi sample
│   ├── horosa_ziwei_export.txt      # 星阙 Horosa horosa-ai-export/2 Zi Wei sample
│   ├── sample_structured_bazi.txt   # AI-ready Bazi prompt payload
│   ├── sample_structured_ziwei.txt  # AI-ready Zi Wei prompt payload
│   └── sample_structured_horosa_bazi.txt
└── tests/
    ├── test_engine.py
    ├── test_chart_pipeline.py
    ├── test_compat_pipeline.py
    ├── test_paipan_pro.py
    └── test_cities_and_blind.py
```

---

## Why the 3-step pipeline / 为什么要先结构化再解读

LLMs often miscalculate Bazi pillars (solar-term boundaries, true solar time, late Zi-hour). Vision models often scramble Zi Wei 12-palace screenshots. This project keeps **deterministic chart facts** separate from **AI interpretation**:

1. **Chart Generation / Import** — built-in Bazi paipan, or paste an external Bazi / Zi Wei export.
2. **AI-Ready Structured Text** — canonical sections, palace boundaries, metadata, and validation warnings.
3. **AI Interpretation** — the model is instructed to treat the structured text as ground truth and never recalculate pillars, palaces, stars, or Si Hua.

---

## Quick Start / 快速开始

### 1. Run Unit Tests / 运行测试

```bash
# macOS / Linux
python3 -m unittest discover -s tests -v

# Windows (Python Launcher)
py -m unittest discover -s tests -v
```

### 2. CLI — Dual-Person Compatibility Match / 双人合盘

```bash
# Offline zero-key demo
python3 match.py \
  --name-a "林晓" --zodiac-a "天秤座" --bazi-a "甲子 丙寅 戊辰 庚申" \
  --name-b "陈远" --zodiac-b "水瓶座" --bazi-b "乙丑 丁卯 癸酉 辛亥" \
  --provider demo

# From solar birth dates + times with True Solar Time & Pro mode
python3 match.py \
  --name-a "林晓" --birth-a 1992-10-08 --time-a 09:30 \
  --name-b "陈远" --birth-b 1994-02-05 --time-b 23:20 \
  --true-solar --city 北京 --late-zi next_day --mode pro \
  --provider grok
```

### 3. CLI — Single-Person Professional Paipan / 单人专业排盘

```bash
python3 match.py --single \
  --name-a "命主示例" --birth-a 1990-07-15 --time-a 23:25 \
  --true-solar --city 乌鲁木齐 --dst --late-zi next_day --mode pro \
  --provider demo
```

### 4. CLI — 3-step Chart → Structured Text → AI Reading

```bash
# Built-in Bazi paipan → structured prompt only
python3 match.py --structured \
  --name-a "命主示例" --birth-a 1990-07-15 --time-a 23:25 \
  --true-solar --city 北京 --dst --late-zi next_day --mode pro \
  --focus career --prompt-only

# Import 问真八字 / 文墨天机 text, then run demo interpretation
python3 match.py --import-chart examples/sample_bazi_export.txt --provider demo --focus relationships
python3 match.py --import-chart examples/sample_ziwei_export.txt --chart-type ziwei --provider demo --focus career
python3 match.py --import-chart examples/horosa_bazi_export.txt --provider demo --focus career

# stdin import
cat examples/sample_ziwei_export.txt | python3 match.py --import-chart - --prompt-only

# JSON payload with structured chart + analysis
python3 match.py --import-chart examples/sample_ziwei_export.txt --provider demo --format json

# List registered adapters / engines
python3 match.py --list-adapters
```

### 5. Local Web UI / 本地网页版

```bash
python3 server.py --port 8787
# Open http://127.0.0.1:8787 in your browser
```

The web UI opens directly into **单人八字排盘**. Enter one person's name, gender, calendar (公历/农历), birth date, and optional birth time. The result is a detailed four-pillar chart with color-coded Five Elements, 十神, 藏干, 纳音, Day Master summary, and Five-Element bars. Optional AI reading stays in a separate card. Dual-person / 合盘 matching is not shown in the web UI.

The **导入命盘 / 结构化解读** tab lets you:

1. Run built-in Bazi paipan **or** paste a Bazi / Zi Wei export.
2. Inspect validation status and one-click copy the AI-ready prompt.
3. Choose a focus (career, relationships, annual trend, …) and run interpretation with any configured provider or offline `demo`.

JSON endpoints:

- `POST /api/paipan` — single-person detailed Bazi chart. Returns 四柱 + 大运 + 流年, plus only the default active year's 流月 and that month's 流日. AI reading is skipped unless `"include_ai": true`. Options may include `city`, `lon`, `tz_offset`, `true_solar`, and `china_dst`.
- `POST /api/paipan/ai` — on-demand 单人 AI 深度解读 for an already generated chart
- `POST /api/paipan/liuyue` — twelve 流月 for one 流年 (`year`, `day_stem`)
- `POST /api/paipan/liuri` — 流日 for one 流月 (`year`, `month_index` 1–12, `day_stem`)
- `POST /api/chart/structure` — Step 1 + Step 2
- `POST /api/chart/read` — Step 1 + Step 2 + Step 3
- `GET /api/adapters` — registered import adapters and engines
- `GET /api/cities` — offline city catalog; optional `?q=` returns ranked Chinese / pinyin / province matches
- `GET /api/health` — version plus which AI providers are configured (never returns secret values)

### 6. Using Gemini (with Optional Cloudflare Workers Relay) on Windows PowerShell

```powershell
$env:GEMINI_BASE_URL = "https://gemini-relay.guansd.workers.dev"
py match.py --name-a "林晓" --birth-a 1992-10-08 --name-b "陈远" --birth-b 1994-02-05 --provider gemini
```

---

## Import adapters / 导入适配器

`import_chart_text()` normalizes the paste, scores every registered adapter, and parses with the best match. You can force an adapter with `--adapter wenmo` or `"adapter": "json"` in the API.

| Adapter id | Typical source | Chart types |
|---|---|---|
| `horosa` | 星阙 Horosa `horosa-ai-export/2` (`[起盘信息]`, Markdown tables, `[...]` sections) | Bazi, Zi Wei |
| `wenmo` | 文墨天机 palace blocks / tree text | Zi Wei, Bazi |
| `wenzhen` | 问真八字 labeled pillars + 大运 | Bazi |
| `xingque` | 星雀 / 星鹊 or iztro-style Markdown | Zi Wei, Bazi |
| `markdown` | Markdown tables and headings | Zi Wei, Bazi |
| `json` | JSON chart objects | Zi Wei, Bazi |
| `generic_ziwei` | Generic 12-palace text blocks | Zi Wei |
| `generic_bazi` | Generic labeled or compact pillars | Bazi |

Built-in generation currently uses engine `builtin_bazi`. Zi Wei is first-class in import → structure → interpretation; a future built-in Zi Wei engine can be registered the same way as `builtin_bazi`.

### How to add a new paipan software adapter

1. Create a class with `adapter_id`, `display_name`, `chart_types`, `detect_score(text)`, and `parse(text, chart_type="auto")`.
2. Return the canonical payload:
   - Bazi: `{"chart_type":"bazi","pillars":{"year","month","day","hour"},"luck_pillars":[...],"metadata":{...},"warnings":[...]}`
   - Zi Wei: `{"chart_type":"ziwei","palaces":[12 palace dicts],"sihua_layers":{"natal","decade","annual"},"metadata":{...},"warnings":[...]}`
3. Register it at import time:

```python
from grok_bazi.adapters import REGISTRY

class MyAppAdapter:
    adapter_id = "myapp"
    display_name = "My Paipan App"
    chart_types = ("ziwei",)

    def detect_score(self, text: str) -> int:
        return 80 if "My Paipan App" in text else 0

    def parse(self, text: str, chart_type: str = "auto") -> dict:
        from grok_bazi.adapters.common import parse_ziwei_payload
        payload = parse_ziwei_payload(text, source="imported_myapp_ziwei")
        payload["adapter_id"] = self.adapter_id
        return payload

REGISTRY.register_importer(MyAppAdapter())
```

4. Reuse helpers in `grok_bazi.adapters.common` (`parse_bazi_payload`, `parse_ziwei_payload`, `parse_common_metadata`) whenever the export is close to labeled palace/pillar text.
5. Add a fixture under `examples/` and a unit test that asserts `adapter_id` plus the canonical fields.

To add a future built-in engine, implement `engine_id`, `display_name`, `chart_type`, and `generate(**kwargs)`, then call `REGISTRY.register_engine(...)`. `structure_chart(..., engine="your_engine")` will pick it up.

---

## Roadmap / 后续规划

- [x] Precise astronomical solar-term (节气) timestamps for exact minute-level Month Pillar transitions
- [x] Da Yun (大运) & Liu Nian (流年) 10-year luck-cycle timeline in Pro Paipan
- [ ] Built-in deterministic Zi Wei Dou Shu paipan engine registered beside `builtin_bazi`
- [ ] Batch compatibility matrix (CSV/JSON import for group / team chemistry exploration)
- [ ] Optional Grok voice / conversational follow-up Q&A on top of structured chart JSON

---

## Third-party attribution / 第三方归属

Blind-school judgment vendors the open-source 真一 ZHENYI / Mingli-AI export (`vendor/zhenyi`, MIT, Copyright (c) 2026 ZhenYi). The original TypeScript engine is executed with Node.js when available; otherwise a Python fallback keeps the same presentation contract. Overseas historical DST rules and Cloudflare deployment are out of scope.

*Disclaimer: For cultural exploration, self-reflection, and entertainment only. / 仅供传统文化交流与娱乐参考。*

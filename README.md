# grok-bazi-match

**Zodiac & Bazi Compatibility Matching + Professional Paipan Engine**
**星座与八字兼容度匹配 & 专业排盘引擎**

A zero-dependency, pure Python 3 standard-library engine that combines deterministic **Western Zodiac** & **Chinese Bazi (八字)** compatibility scoring, professional **Single-Person Bazi Paipan (单人排盘)**, and multi-provider LLM narrative analysis (**Grok**, **Gemini**, **Groq**, **Zhipu**, **Ollama**, and offline `demo`).

Built as an open-source project for **Grok for Builders**.

---

## Features / 核心特性

- **Zero External Dependencies / 零第三方依赖**: Runs out of the box with Python 3 standard library on Windows, macOS, and Linux (no `pip install`).
- **Dual-Person Compatibility Engine / 双人合盘兼容度引擎**:
  - **Western Zodiac (星座)**: 12 signs (English & Chinese), 4 Elements (火/土/风/水), 3 Modalities (基本/固定/变动), angular aspects (合相/半六合/六合/刑克/三合/梅花相/对冲) → 0–100 score + strengths & watchouts.
  - **Chinese Bazi (八字合婚/兼容度)**: 10 Heavenly Stems (天干五合、天干相冲), 12 Earthly Branches (地支六合、三合、六冲), Day Master / Spouse Palace synergy (日主与日支), and Five-Element complementarity & balance (五行互补与均衡).
  - **Transparent Combined Score**: 40% Zodiac + 60% Bazi when both are provided, or standalone 100% when only one is given.
- **Single-Person Professional Paipan / 单人专业八字排盘**:
  - **True Solar Time (真太阳时)**: Longitude offset from 120°E + Equation of Time (均时差), with a built-in dictionary of 21 major Chinese cities (北京/上海/济南/广州/深圳/成都/西安/乌鲁木齐等) plus custom `--lon`.
  - **Daylight Saving Time (夏令时, `--dst`)**: Subtracts 1 hour before solar-time calculation.
  - **Late Zi-Hour Rule (晚子时, `--late-zi`)**: Supports `next_day` (default, 23:00–23:59 advances Day Pillar) or `same_day`.
  - **Simple vs Pro Display Mode (`--mode simple|pro`)**: `pro` mode reveals **Hidden Stems (地支藏干)**, **Ten Gods (十神 relative to Day Master)**, and **60-Jiazi Nayin (六十甲子纳音)**.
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
├── match.py                         # CLI entry point (dual match & single paipan)
├── server.py                        # Zero-dep local Web UI + JSON API server
├── web/
│   └── index.html                   # Responsive bilingual single-page UI
├── src/grok_bazi/
│   ├── __init__.py
│   ├── engine.py                    # Deterministic Zodiac & Bazi compatibility engine
│   ├── paipan.py                    # Single-person Paipan (True Solar, DST, Late Zi, Pro mode)
│   ├── providers.py                 # Grok / Gemini / Groq / Zhipu / Ollama / demo narratives
│   └── cli.py                       # CLI argument parsing & Markdown/JSON formatting
├── examples/
│   ├── sample_match_report.md       # Sample dual-person compatibility report (--provider demo)
│   └── sample_paipan_pro.md         # Sample single-person Pro paipan report
└── tests/
    └── test_engine.py               # Unit tests (Zodiac, Bazi, True Solar, DST, Late Zi, CLI)
```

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

### 4. Local Web UI / 本地网页版

```bash
python3 server.py --port 8787
# Open http://127.0.0.1:8787 in your browser
```

### 5. Using Gemini (with Optional Cloudflare Workers Relay) on Windows PowerShell

```powershell
$env:GEMINI_BASE_URL = "https://gemini-relay.guansd.workers.dev"
py match.py --name-a "林晓" --birth-a 1992-10-08 --name-b "陈远" --birth-b 1994-02-05 --provider gemini
```

---

## Roadmap / 后续规划

- [ ] Precise astronomical solar-term (节气) timestamps for exact minute-level Month Pillar transitions
- [ ] Da Yun (大运) & Liu Nian (流年) 10-year luck-cycle timeline in Pro Paipan
- [ ] Batch compatibility matrix (CSV/JSON import for group / team chemistry exploration)
- [ ] Optional Grok voice / conversational follow-up Q&A on top of structured Bazi JSON

---

*Disclaimer: For cultural exploration, self-reflection, and entertainment only. / 仅供传统文化交流与娱乐参考。*

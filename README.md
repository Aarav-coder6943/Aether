# Aether (effects)

A webcam hand-tracking visual and sound playground. Your hands drive particle and physics "worlds" — galaxies, lightning, magic-wand trails, water ripples — while a built-in synthesizer turns movement into sound.


## Screenshots

![Aether - glow effects preview](docs/screenshots/effects.png)

## Features

- **Hand tracking** — MediaPipe hand landmarks from the webcam drive every effect
- **Physics worlds** — particle and fluid simulations (`physics/`)
- **Multiple worlds** — galaxy, lightning, magic wand, ripple and more
- **Two render backends** — ModernGL GPU path with a painter/2D fallback (`rendering/`)
- **Sound engine** — real-time synthesized audio reacting to your input (`audio/`)
- **Configurable** — world and parameter selection via `aether/config.py`

## Tech Stack

Python 3.10+, PySide6, OpenCV, MediaPipe, ModernGL, NumPy

## Getting Started

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Run it:

```bat
run.bat
```

or `python main.py`.

## Project Layout

```
effects/
├── main.py              # Entry point
├── aether/
│   ├── core/            # App loop, hand tracker, input state
│   ├── physics/         # Particle and water simulations
│   ├── rendering/       # GL and painter backends, overlay
│   ├── audio/           # Sound engine and synthesizer
│   └── config.py        # World/parameter configuration
├── assets/              # Generated audio and visual assets
├── scripts/             # Utility scripts
└── requirements.txt
```

## Notes

- Requires a webcam; good lighting improves hand-tracking stability.
- Audio output requires a working sound device.

---

**About the author:** I'm Aarav, a 15-year-old developer, and this project is one of my self-taught experiments. Found a bug or have an idea? Open an issue — I'd love to hear it.
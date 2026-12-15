# Series Production Studio — Quick Start

The repository now has a dedicated, browser-based workspace for planning multi-genre series and managing character briefs.

## Start the platform

Install the project dependencies:

```bash
python -m pip install -r requirements.txt
```

Launch the integrated web application:

```bash
python series_app.py
```

Open:

- Main workspace: http://127.0.0.1:8000/
- Series Production Studio: http://127.0.0.1:8000/series
- Existing ComfyUI Video Studio: http://127.0.0.1:8000/studio

To access it from another device on your local network, configure a strong password and a persistent Flask secret key first:

```bash
APP_PASSWORD="choose-a-strong-password"
FLASK_SECRET_KEY="use-a-long-random-secret"
python series_app.py --host 0.0.0.0 --port 8000
```

Keep ComfyUI and other GPU service ports private. Expose only the authenticated web app behind HTTPS or a trusted tunnel.

## Current capabilities

- Create and persist a Series Bible.
- Select modern, overpowered/power-fantasy, historical, fantasy, science-fiction, action, or mixed genres.
- Record era, location, visual direction, world rules, and power-system rules.
- Add characters with story role, description, appearance, personality, abilities, equipment, and exact scenario context.
- Generate a reviewable character prompt from the selected series canon.
- Enforce three sequential approval checks; the final approval requires the exact text `OK`.
- Reset the approval flow by starting a fresh review after revising the character.

Project records are stored under `data/series/projects/` by default. Set `SERIES_DATA_DIR` to use another persistent location.

## Important integration boundary

The Series Studio currently creates and reviews the character brief and enforces its approval state. It does **not yet call Ara3D** or export a 3D character. The existing ComfyUI Video Studio remains a separate video workflow and can be opened from the Series Studio. The next integration milestone is to connect an approved character package to the Ara3D export pipeline and then connect shot planning, character continuity, and final rendering.

## Tests

Run the series platform tests:

```bash
python -m unittest tests.test_series_platform_core tests.test_series_platform_service -v
```

GitHub Actions runs these tests on changes to the Series Studio.

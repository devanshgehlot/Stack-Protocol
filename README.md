# STARK PROTOCOL

A single-screen multiverse monitor for a presenter-led threat-response demo. Twelve realities are shown: five operational with simulated sensor readings, anchor integrity, incident logs, and canon context; seven are clearly marked display-only references. Normal monitoring starts stable and creates no incidents on its own.

## Start the app (PowerShell)

From this workspace root, open two terminals. In terminal one:

```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```

In terminal two:

```powershell
cd frontend
npm run dev
```

Open the Vite URL it prints, usually http://localhost:5173. Backend API docs are at http://localhost:8000/docs. On a fresh checkout, create the Python environment and install `backend/requirements.txt` first.

## Presenter workflow

1. The monitor opens in a stable state. Click any of the five active planets to inspect telemetry; the seven outer display-only worlds show a name, universe number, and stable display status.
2. Choose **Incursion event** or **Doom Protocol / corrupted telemetry**, then flip **Run crisis**.
3. The incident takes over the screen. Containable scenarios offer a prototype response. If the selected story has no verified fix, the screen says so, models the collision, plays one full-screen destruction GIF for both lost realities, and returns to the monitor automatically. The two lost worlds remain removed while the surviving realities stay inspectable; starting another crisis restores the demo baseline automatically.
4. Doom Protocol offers three repeatable sample feeds: a false alarm, a masked genuine threat, and conflicting evidence that remains uncertain. Compare raw equal-weight readings with the trust-aware assessment, then choose adaptation, containment, or hold. Containment is accepted only for a supported threat; insufficient evidence calls for another independent reading.
5. Returning after a containable incident resets the simulation. After an unavoidable collision, the two active worlds stay removed while the surviving worlds remain usable. Starting a new crisis restores the demo baseline; no manual reset is needed. The selected universe persists across reloads; reconnecting polls state and never replays a demo command.

## Story references and simulation limits

Marvel references give context for dreamwalking, multiversal incursions, local boundary anomalies, and Anchor Beings. Earth-1610 appears as a display-only reference in the Secret Wars (2015) scenario. Earth-838 is the active simulation stand-in because Earth-1610 is not among the five operational realities. Incursion pair selection, thresholds, countdowns, sensor feeds, probability values, containment effects, and Doom Protocol scoring are prototype behavior, not Marvel canon or measured physical quantities. Doom Protocol sample data is synthetic and does not alter the universe monitor's live state.

Uploaded story media lives in `frontend/public/media/`. It provides context for the presenter and does not affect simulation calculations. The no-fix outcome uses one full-screen GIF: `outcome-earth-616.gif` in `frontend/public/media/`. It represents both Earth-616 and Earth-838 being destroyed, then returns to the monitor automatically after about three seconds. If the GIF is absent, a full-screen upload placeholder appears for the same interval.

## Verification

From `frontend/`, run `npm run build` and `npm test`. The frontend suite covers the stable baseline, controlled incursions, Doom false-alarm reduction, masked-threat detection, uncertainty handling, and offline containment decisions. The backend exposes `/api/state`, `/api/mode`, `/api/simulate`, `/api/intervene`, `/api/demo/collision`, `/api/reset`, and the Doom Protocol routes `/api/doom/samples`, `/api/doom/assess`, and `/api/doom/respond`.

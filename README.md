# touch-any-screen

Turn a normal laptop screen into a touchscreen using a phone camera and the laptop's own microphone. Hackathon project, in progress.

**How it works**

- **Where you tapped:** a phone on a stand films the screen. A hand tracker finds your index fingertip, and a one-time calibration maps camera pixels to screen pixels.
- **When you tapped:** the laptop microphone hears the low thump of a finger hitting the glass.
- **Rejecting noise:** a thump only counts if the camera sees a fingertip over the screen at that moment, so typing and talking do not click.

## Status

This repo currently holds the feasibility experiments. Each one is a single web page plus a tiny local server, run on a MacBook Air (M4) with an iPhone as the camera. There is no packaged app yet.

| # | Experiment | Question | Result so far |
|---|---|---|---|
| 01 | `tap-audio` | Can the built-in mic hear a finger tap in a loud room? | 14 of 14 firm taps detected (16-30 dB over background). Soft taps are not detectable. |
| 02 | `finger-tracking` | Can a phone camera locate a fingertip on the screen? | Hand seen in every frame. About 26 px typical error, 1-3 px jitter. |
| 03 | `tap-fusion` | Do sound + position together make correct taps? | 16 of 16 large tiles, 9 of 12 small buttons, 0 false taps while typing, talking or hovering. |
| 04 | `sound-only-zones` | Can sound alone tell where you tapped (no camera)? | No. About 30% for 12 zones (chance is 8%). The camera stays. |
| 05 | `live-clicks` | Can taps drive the real macOS cursor? | Yes. 34 taps became real clicks in Safari in a first session, and tracking kept running with the page in the background. Accuracy is decent, not precise: tap readings scatter 20-30 px. Double-click and press-hold-drag work but drags are rough. The cursor follows a hovering fingertip, and a magnified view of what is under the finger floats above it (needs Screen Recording permission). |
| 06 | `finger-trace-calibration` | Can you calibrate by tracing the screen edge with two fingers? | Built, not yet measured. |
| 07 | `setup-check` | Where does the phone need to be? | Live framing guide plus a nine-point finger test. With the phone propped and steady, the screen at about 44% of the picture width and about 29% free on each side: hand seen in 100% of frames at all nine points, 27 px typical miss, 10 px after removing the constant offset. A hand-held phone, or a hand cut off by the picture edge, breaks tracking. |

Numbers come from single sessions with one person, so treat them as indications, not benchmarks.

## Running an experiment

Each folder has a `server.py` and one HTML page.

```bash
python3 experiments/02-finger-tracking/server.py
```

Then open the `localhost` address for that experiment (the port is at the bottom of its `server.py`) in Safari and follow the on-screen steps. Results are saved into that experiment's `out/` folder, which is not committed.

Notes:

- `05-live-clicks` posts real mouse clicks. It needs macOS's system Python (`/usr/bin/python3`, which ships the Quartz bindings) and Accessibility permission for whatever launches it.
- Experiments that use the phone expect it to appear as a camera on the Mac (Continuity Camera).
- The hand tracker (MediaPipe Hand Landmarker) is loaded from a CDN, so the page needs internet access.
- The `analyze_*.py` scripts need `numpy` and take the `out/` folder as their argument.

## Planned

- Supabase: account on the laptop, pair a phone by scanning a QR code, stream pointer events over Realtime.
- Snap taps to the nearest clickable element using the macOS accessibility tree.
- A desktop app that replaces the test pages.

## Supabase

`supabase/` holds the pairing layer: the laptop signs in (Supabase Auth, anonymous account), creates a row in `sessions` (Postgres + RLS, see `schema.sql`) and shows a QR code. The phone scans it and joins the same Supabase Realtime Broadcast channel; taps travel phone to laptop over that channel and the laptop hands them to the local click helper. The account is what a laptop's sessions and saved calibration (homography, tap offset) belong to, so any phone can be the camera. Run `schema.sql` in a project, enable anonymous sign-ins, open `pair.html` and paste the project URL and anon key.

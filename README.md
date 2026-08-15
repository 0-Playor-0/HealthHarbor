# HealthHarbor

A community-driven fitness tracker built for Codingal Hackathon 2024. HealthHarbor combines everyday health tracking (sleep, water, steps, calories) with a moderated group chat, a chatbot check-in ("Fitbot"), and a points-based leaderboard to keep people motivated together instead of alone.

## Features

- **Dashboard** — daily calories, lifetime steps, water glasses, and points at a glance, plus a YouTube-powered exercise video search.
- **Sleep tracker** — log a start/end time, see recent nights, and earn points per hour slept.
- **Water tracker** — one-tap logging of 1/3/5 glasses with a running daily total.
- **Steps tracker** — manual step entry that earns points per 1,000 steps.
- **Calorie tracker** — log a food item from a ~190-entry calorie database (`data/food_calories.json`) and see today's total.
- **Public posts** — share a photo with a caption, like, comment, and share.
- **Community chat** — create chat spaces, invite members by username, and chat in real time over WebSockets (Flask-SocketIO).
- **Toxicity & sentiment moderation** — every chat message is optionally screened by external ML models before it's broadcast (see below).
- **Fitbot check-in** — when the sentiment model flags a message as negative, Fitbot posts a supportive check-in message to the room.
- **Leaderboard** — ranks everyone by points earned across all trackers and chat activity.
- **Light/dark theme** — toggle in the navbar, persisted per browser, defaults to system preference.

## Tech stack

- **Backend:** Python, Flask, Flask-SocketIO (WebSocket chat)
- **Frontend:** Jinja templates, Bootstrap 5, Bootstrap Icons, vanilla JS
- **Storage:** flat text files (`users.txt`, `posts.txt`, `tracker_<user>.txt`, `storage/userData.txt`) — no database required
- **External APIs:** YouTube Data API (exercise videos), plus your own toxicity/sentiment model endpoints (see below)

## Toxicity & sentiment moderation

Chat messages are checked against two independently-hosted ML model endpoints before they're shown to the room:

| Env var | Purpose |
|---|---|
| `TOXICITY_URL` | Endpoint that flags toxic/harmful messages. Flagged messages are replaced with a censored placeholder instead of the original text. |
| `FEELING_URL` | Endpoint that classifies message sentiment. When it detects a negative emotion, Fitbot posts a check-in message to the room and no points are awarded for that message; otherwise the sender earns +5 points. |

Both are called by `check_model()` in `app.py`, which POSTs `{"StringInput": "<message>"}` and expects the response body to contain `key:True`/`key:False` lines — the first `key` with value `True` is treated as the flag.

**Moderation is optional and fails open by design.** If either env var is unset, or the endpoint times out or errors, the message still sends unmoderated — a downed model never blocks chat. This also means you can run HealthHarbor's core features with zero external services configured; the moderation endpoints are the only feature that needs them.

## Getting started

Requires Python 3.10+.

```bash
cd FitnessApp
python3 -m venv .venv
source .venv/bin/activate
pip install flask flask-socketio werkzeug requests pillow pandas fuzzywuzzy
python app.py
```

The app starts on `http://localhost:5000`. Two accounts (`Ojas` / `Rael`) already exist in `users.txt` for local testing, or register a new one.

## Environment variables

All are optional — the app runs with sensible defaults if none are set.

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | `dev-only-change-me` | Flask session signing key. Set a real secret before deploying anywhere public. |
| `TOXICITY_URL` | unset (moderation disabled) | Toxicity-check model endpoint, see above. |
| `FEELING_URL` | unset (moderation disabled) | Sentiment-check model endpoint, see above. |
| `YOUTUBE_API_KEY` | unset (video search returns no results) | YouTube Data API key for the dashboard's exercise video search. |

## Project structure

```
FitnessApp/
  app.py                 Flask app: routes, SocketIO chat, tracker logic
  templates/              Jinja templates
  static/                 CSS, JS, uploaded images
  users.txt, posts.txt,   Flat-file storage — the app's "database"
  tracker_<user>.txt
data/
  food_calories.json      Calorie lookup table used by the calorie tracker
```

## Credits

Built by **Ojas Kulkarni**, **Deeptarka Dey**, and **Sumaira** for Codingal Hackathon 2024.

## License

[Mozilla Public License 2.0](LICENSE)

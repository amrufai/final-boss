# Opportunity Scout

A multi-agent career research tool. Four Backboard AI assistants work in
sequence — **Scout** finds real, currently-open opportunities, **Strategist**
ranks them against your profile, **Advocate** drafts a pitch for the best
match, and **Critic** reviews it before the Advocate produces a final,
revised pitch — all served through a single-page Flask app with a dark,
green/gold "career growth" theme.

## Architecture

- **Backend**: Flask (async routes, `async def` + the `backboard` async SDK
  directly — no manual `asyncio.run()` bridging needed).
- **Frontend**: Static HTML/CSS/JS SPA served by Flask (`templates/index.html`,
  `static/style.css`, `static/app.js`). One textarea, one button, a live
  status list, and five tabs for the pipeline's output.
- **AI**: [`backboard-sdk`](https://pypi.org/project/backboard-sdk/) via
  `BackboardClient`. Four assistants (Scout, Strategist, Advocate, Critic) are
  created once and their ids are cached in `agents.json` next to `app.py`.

## Setup

1. Install dependencies (Python 3.10+):

   ```bash
   pip install -r requirements.txt
   ```

2. Export your Backboard API key (never hardcode it):

   ```bash
   export BACKBOARD_API_KEY="your_key_here"
   ```

## Run

```bash
python app.py
```

The app starts on **http://127.0.0.1:5000**. On first launch it creates the
four assistants and writes their ids to `agents.json`; subsequent launches
reuse those ids.

Open **http://127.0.0.1:5000** in a browser, paste in a profile, and click
**Find Opportunities**. The status panel updates live as each agent runs
(Scout → Strategist → Advocate → Critic → Advocate revision), then the five
tabs fill in:

| Tab | Produced by |
| --- | --- |
| Raw Findings | Scout |
| Ranked Matches | Strategist |
| First Draft | Advocate |
| Critic's Notes | Critic |
| Final Pitch | Advocate |

## API

`POST /api/scout`

```json
{ "profile": "free-text description of your background and goals" }
```

Returns:

```json
{
  "raw_opportunities": [...],
  "ranked_matches": [...],
  "first_draft": "...",
  "critique": ["...", "...", "..."],
  "final_pitch": "..."
}
```

On failure (empty findings, an SDK error, or malformed JSON from a model) the
endpoint returns a `400`/`500`/`502` with `{"error": "..."}` instead of
crashing the server.

## Notes

- Scout calls run with `web_search="Auto"`, `llm_provider="openai"`,
  `model_name="gpt-4o"`, `stream=False`, per spec, so results are backed by
  live web search rather than the model's static training data.
- All JSON-producing agent responses are stripped of markdown code fences
  (` ```json ... ``` `) before `json.loads()` to avoid parser crashes.
- Delete `agents.json` to force the app to recreate the four assistants on
  the next run.

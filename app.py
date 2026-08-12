"""Opportunity Scout - a 4-agent Backboard pipeline behind a Flask web app.

Run with:
    python app.py

Requires BACKBOARD_API_KEY in the environment.
"""

import asyncio
import json
import os
import re
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from backboard import BackboardClient
from backboard.exceptions import BackboardError

APP_DIR = Path(__file__).resolve().parent
AGENTS_FILE = APP_DIR / "agents.json"

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Agent definitions
# ---------------------------------------------------------------------------

SCOUT_PROMPT = (
    "You are a sharp opportunity researcher for jobs, scholarships, grants, "
    "and fellowships. Return ONLY a valid JSON array of 6-10 real, currently "
    "open opportunities. Each object must have: title, organization, type, "
    "deadline (if known), eligibility, and source_link. If you cannot find a "
    "real link, OMIT the item. Do not invent anything."
)

STRATEGIST_PROMPT = (
    "You are a blunt, no-flattery career strategist. Rank the provided "
    "opportunities against the user's profile. Drop bad fits. Return a JSON "
    "array of the top 3-5 matches, adding a why_this_fits string and an "
    "integer fit_score (out of 10) to each object."
)

ADVOCATE_PROMPT = (
    "You are a persuasive but honest application writer. Draft a tailored "
    "150-250 word email-style pitch for the #1 ranked opportunity using only "
    "genuine strengths from the profile. No invented credentials."
)

CRITIC_PROMPT = (
    "You are a tough but fair application reviewer. Provide exactly 3 "
    "specific, concrete improvements for the pitch. No vague praise. Return "
    "as a JSON array of strings."
)

AGENT_DEFS = {
    "scout": {"name": "Opportunity Scout - Scout", "system_prompt": SCOUT_PROMPT},
    "strategist": {"name": "Opportunity Scout - Strategist", "system_prompt": STRATEGIST_PROMPT},
    "advocate": {"name": "Opportunity Scout - Advocate", "system_prompt": ADVOCATE_PROMPT},
    "critic": {"name": "Opportunity Scout - Critic", "system_prompt": CRITIC_PROMPT},
}

_assistant_ids: dict[str, str] = {}
_setup_lock = asyncio.Lock()


def get_client() -> BackboardClient:
    api_key = os.environ.get("BACKBOARD_API_KEY")
    if not api_key:
        raise RuntimeError(
            "BACKBOARD_API_KEY is not set. Export your Backboard API key before "
            "starting the server."
        )
    return BackboardClient(api_key=api_key)


async def ensure_assistants(client: BackboardClient) -> dict:
    """Load agents.json if present, otherwise create the four assistants and
    persist their ids. Safe to call repeatedly; only creates once."""
    global _assistant_ids

    async with _setup_lock:
        if _assistant_ids:
            return _assistant_ids

        if AGENTS_FILE.exists():
            try:
                saved = json.loads(AGENTS_FILE.read_text())
                if all(key in saved for key in AGENT_DEFS):
                    _assistant_ids = saved
                    return _assistant_ids
            except (ValueError, KeyError):
                pass  # fall through and recreate

        created = {}
        for key, definition in AGENT_DEFS.items():
            assistant = await client.create_assistant(
                name=definition["name"],
                system_prompt=definition["system_prompt"],
            )
            created[key] = str(assistant.assistant_id)

        AGENTS_FILE.write_text(json.dumps(created, indent=2) + "\n")
        _assistant_ids = created
        return _assistant_ids


def extract_text(response) -> str:
    """Pull the assistant's text reply out of a ChatMessagesResponse."""
    messages = getattr(response, "messages", None) or []
    for msg in reversed(messages):
        role = msg.get("role")
        if role and str(role).lower() != "assistant":
            continue
        content = msg.get("content")
        if content:
            return content
    # fall back to the very last message content, whatever the role
    if messages and messages[-1].get("content"):
        return messages[-1]["content"]
    return ""


def strip_json_fences(text: str) -> str:
    """Strip markdown code fences (```json ... ``` or ``` ... ```) around a
    JSON payload before handing it to json.loads()."""
    cleaned = text.strip()
    cleaned = re.sub(r"^```[a-zA-Z]*\s*\n?", "", cleaned)
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    return cleaned.strip()


def parse_json_array(text: str, step_label: str):
    cleaned = strip_json_fences(text)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        # Some models wrap the array in extra prose; try to salvage the first
        # top-level [...] block before giving up.
        match = re.search(r"\[.*\]", cleaned, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(0))
            except json.JSONDecodeError:
                raise ValueError(f"{step_label} did not return valid JSON: {exc}") from exc
        else:
            raise ValueError(f"{step_label} did not return valid JSON: {exc}") from exc
    if not isinstance(data, list):
        raise ValueError(f"{step_label} did not return a JSON array.")
    return data


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

async def run_pipeline(profile: str) -> dict:
    client = get_client()
    try:
        ids = await ensure_assistants(client)

        # ---- Step 1: Scout --------------------------------------------
        scout_thread = await client.create_thread(ids["scout"])
        scout_response = await client.add_message(
            thread_id=scout_thread.thread_id,
            content=f"User profile:\n{profile}",
            web_search="Auto",
            llm_provider="openai",
            model_name="gpt-4o",
            stream=False,
        )
        scout_text = extract_text(scout_response)
        if not scout_text:
            raise ValueError("Scout returned an empty response.")
        raw_opportunities = parse_json_array(scout_text, "Scout")
        if not raw_opportunities:
            raise ValueError("Scout found no opportunities.")

        # ---- Step 2: Strategist ----------------------------------------
        strategist_thread = await client.create_thread(ids["strategist"])
        strategist_response = await client.add_message(
            thread_id=strategist_thread.thread_id,
            content=(
                f"User profile:\n{profile}\n\n"
                f"Opportunities found:\n{json.dumps(raw_opportunities, indent=2)}"
            ),
            llm_provider="openai",
            model_name="gpt-4o",
            stream=False,
        )
        strategist_text = extract_text(strategist_response)
        if not strategist_text:
            raise ValueError("Strategist returned an empty response.")
        ranked_matches = parse_json_array(strategist_text, "Strategist")
        if not ranked_matches:
            raise ValueError("Strategist found no good matches.")

        top_match = ranked_matches[0]

        # ---- Step 3: Advocate (first draft) ----------------------------
        advocate_thread = await client.create_thread(ids["advocate"])
        advocate_response = await client.add_message(
            thread_id=advocate_thread.thread_id,
            content=(
                f"User profile:\n{profile}\n\n"
                f"Top-ranked opportunity:\n{json.dumps(top_match, indent=2)}"
            ),
            llm_provider="openai",
            model_name="gpt-4o",
            stream=False,
        )
        first_draft = extract_text(advocate_response)
        if not first_draft:
            raise ValueError("Advocate returned an empty draft.")

        # ---- Step 4: Critic ----------------------------------------------
        critic_thread = await client.create_thread(ids["critic"])
        critic_response = await client.add_message(
            thread_id=critic_thread.thread_id,
            content=f"Pitch to review:\n{first_draft}",
            llm_provider="openai",
            model_name="gpt-4o",
            stream=False,
        )
        critic_text = extract_text(critic_response)
        if not critic_text:
            raise ValueError("Critic returned an empty response.")
        critique = parse_json_array(critic_text, "Critic")
        if not critique:
            raise ValueError("Critic returned no feedback.")

        # ---- Step 5: Advocate revises in the SAME thread ------------------
        revision_response = await client.add_message(
            thread_id=advocate_thread.thread_id,
            content=(
                "The critic reviewed your draft and gave this feedback:\n"
                f"{json.dumps(critique, indent=2)}\n\n"
                "Please write one revised pitch that addresses all of this "
                "feedback. Return only the revised pitch text."
            ),
            llm_provider="openai",
            model_name="gpt-4o",
            stream=False,
        )
        final_pitch = extract_text(revision_response)
        if not final_pitch:
            raise ValueError("Advocate returned an empty revised pitch.")

        return {
            "raw_opportunities": raw_opportunities,
            "ranked_matches": ranked_matches,
            "first_draft": first_draft,
            "critique": critique,
            "final_pitch": final_pitch,
        }
    finally:
        await client.aclose()


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/scout", methods=["POST"])
async def api_scout():
    payload = request.get_json(silent=True) or {}
    profile = (payload.get("profile") or "").strip()
    if not profile:
        return jsonify({"error": "Please provide a profile description."}), 400

    try:
        result = await run_pipeline(profile)
    except BackboardError as exc:
        return jsonify({"error": f"Backboard API error: {exc}"}), 502
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 500
    except Exception as exc:  # noqa: BLE001 - last-resort guard, never crash
        return jsonify({"error": f"Unexpected server error: {exc}"}), 500

    return jsonify(result)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)

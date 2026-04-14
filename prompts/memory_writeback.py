"""Prompt templates for paper-style social-memory curation."""


def generate_thread_summary_prompt(
    topic: str,
    thread_id: str,
    transcript: str,
) -> str:
    return f"""Summarize the high-signal reception in this stand-up discussion thread.

Round topic:
{topic}

Thread id:
{thread_id}

Transcript:
{transcript}

Task:
Compress only reusable community reception: explicit critique or advice, recurring praise or complaint, memorable audience reaction, or discussion drift that could affect later writing. Do not invent facts.

Return JSON:
{{
  "summary": "2-4 sentences capturing reusable reception.",
  "targetPerformer": "performer name or null",
  "importance": 0.7
}}
"""


def generate_thread_summary_system_message() -> str:
    return "You curate public reception into concise social-memory items. Output valid JSON only."

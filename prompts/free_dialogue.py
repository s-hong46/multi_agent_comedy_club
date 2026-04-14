"""Prompt templates for threaded free dialogue with willingness scoring."""


def generate_free_dialogue_prompt(
    agent_name: str,
    agent_role: str,
    agent_persona_card: str,
    topic: str,
    bounded_context_block: str,
    current_step: int,
) -> str:
    context_section = bounded_context_block or "(none)"
    return f"""You are deciding how to participate in a stand-up comedy community discussion. Treat the persona dossier below as authoritative.

Agent persona dossier:
{agent_persona_card}

Round topic:
{topic}

Paper sandbox bounded context:
{context_section}

Current dialogue step: {current_step}

Task:
Decide whether {agent_name} ({agent_role}) should speak at this step. Output a willingness score w in [0, 1]. If willingness is low, you may leave content empty. If willingness is high enough, produce one concise but meaningful message suitable for a threaded public discussion. Your content should reflect the agent's own taste, role, and social background rather than a neutral summary.

Requirements:
- be faithful to the persona dossier and role
- stay grounded in the current round and bounded context
- do not produce long essays; 1 to 4 sentences is enough
- replyTo is optional and should name the primary agent you are responding to
- replyToThreadId is optional and should be used when you clearly want to continue an existing thread
- mentions should list any named agents you explicitly reference

Return JSON:
{{
  "willingness": 0.0,
  "dialogueType": "comment/question/reaction/critique/reply",
  "content": "",
  "mentions": [],
  "replyTo": null,
  "replyToThreadId": null,
  "reasoning": "brief reasoning"
}}
"""


def generate_free_dialogue_system_message() -> str:
    return "You simulate one agent in a threaded comedy discussion. The persona dossier is authoritative. Output valid JSON only."

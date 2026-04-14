"""
Agent class definitions
"""
from typing import Dict, List, Any


class Agent:
    """Base agent class"""

    def __init__(self, data: Dict[str, Any]):
        self.name = data.get('name', 'Unknown')
        self.role = data.get('role', 'unknown')
        self.description = data.get('description', '')
        self.background = data.get('background', '')
        self.interests = data.get('interests', [])
        self.speaking_propensity = data.get('speakingPropensity', 50)
        self.interest_triggers = data.get('interestTriggers', [])

        # Additional attributes
        self.rebuttal_propensity = data.get('rebuttalPropensity', 50)
        self.full_narrative = data.get('fullNarrative', '')
        self.persona_prompt = data.get('personaPrompt', '')
        self.comedy_preferences = data.get('comedyPreferences', {})
        self.personality_traits = data.get('personalityTraits', [])

        # State
        self.last_speak_step = -100  # Last step when agent spoke
        self.speak_count = 0  # Total number of speeches
        self.recent_speaks_history = []  # Recent speaking history (for frequency penalty)

        # Debug: warn if missing required fields
        if not data.get('name'):
            print(f"Warning: Agent missing name field: {data}")

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'name': self.name,
            'role': self.role,
            'description': self.description,
            'background': self.background,
            'interests': self.interests,
            'speaking_propensity': self.speaking_propensity,
            'interest_triggers': self.interest_triggers,
            'rebuttal_propensity': self.rebuttal_propensity,
            'full_narrative': self.full_narrative,
            'personaPrompt': self.persona_prompt,
            'comedy_preferences': self.comedy_preferences,
            'personality_traits': self.personality_traits,
            'last_speak_step': self.last_speak_step,
            'speak_count': self.speak_count
        }


class Performer(Agent):
    """Performer agent"""

    def __init__(self, data: Dict[str, Any]):
        super().__init__(data)

        # Performer-specific attributes
        self.criticism_resilience = data.get('criticismResilience', 50)
        self.intolerance_triggers = data.get('intoleranceTriggers', [])

        # Performer state
        self.learnings = data.get('learnings', [])  # Learned insights
        self.performances_given = data.get('performances_given', 0)

    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        base.update({
            'criticism_resilience': self.criticism_resilience,
            'intolerance_triggers': self.intolerance_triggers,
            'learnings': self.learnings,
            'performances_given': self.performances_given
        })
        return base

    def add_learning(self, learning: str):
        """Add learning insight"""
        self.learnings.append(learning)
        # Keep only the most recent 10 learnings
        if len(self.learnings) > 10:
            self.learnings = self.learnings[-10:]


class Critic(Agent):
    """Critic agent"""

    def __init__(self, data: Dict[str, Any]):
        super().__init__(data)

        # Critic-specific attributes
        self.intolerance_triggers = data.get('intoleranceTriggers', [])

        # Critic state
        self.reviews_written = 0


    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        base.update({
            'intolerance_triggers': self.intolerance_triggers,
            'reviews_written': self.reviews_written
        })
        return base


class Audience(Agent):
    """Audience agent"""

    def __init__(self, data: Dict[str, Any]):
        super().__init__(data)

        # Audience state
        self.posts_made = 0

    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        base.update({
            'posts_made': self.posts_made
        })
        return base


class Moderator(Agent):
    """Moderator agent"""

    def __init__(self, data: Dict[str, Any]):
        super().__init__(data)
        self.interventions_made = data.get('interventions_made', 0)
        self.topics_announced = data.get('topics_announced', 0)

    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        base.update({
            'interventions_made': self.interventions_made,
            'topics_announced': self.topics_announced
        })
        return base

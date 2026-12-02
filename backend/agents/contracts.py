"""Small output contracts that Spark Lite can satisfy and the app can validate."""

from __future__ import annotations


PROFILE_SCHEMA = {
    "type": "object",
    "properties": {
        "updated_profile": {
            "type": "object",
            "properties": {
                "knowledge_base": {"type": "string"},
                "cognitive_style": {"type": "string"},
                "learning_pace": {"type": "string"},
                "weak_points": {"type": "array", "items": {"type": "string"}},
                "goal_orientation": {"type": "string"},
                "subject_interests": {"type": "array", "items": {"type": "string"}},
            },
        },
        "response": {"type": "string"},
        "next_questions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["updated_profile", "response", "next_questions"],
}

PATH_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "description": {"type": "string"},
        "stages": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "goals": {"type": "array", "items": {"type": "string"}},
                    "topics": {"type": "array", "items": {"type": "string"}},
                    "estimated_hours": {"type": "number"},
                    "prerequisites": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["name", "goals", "topics", "estimated_hours"],
            },
        },
    },
    "required": ["title", "description", "stages"],
}

PROFILE_NARRATIVE_SCHEMA = {
    "type": "object",
    "properties": {
        "strengths": {"type": "array", "items": {"type": "string"}},
        "weaknesses_to_address": {"type": "array", "items": {"type": "string"}},
        "specific_feedback": {"type": "string"},
        "next_focus_recommendations": {"type": "array", "items": {"type": "string"}},
        "motivational_message": {"type": "string"},
    },
    "required": [
        "strengths",
        "weaknesses_to_address",
        "specific_feedback",
        "next_focus_recommendations",
        "motivational_message",
    ],
}

SAFETY_SCHEMA = {
    "type": "object",
    "properties": {
        "is_safe": {"type": "boolean"},
        "issues": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["is_safe", "issues", "confidence"],
}

QUESTION_ITEM_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "content": {"type": "string"},
        "question_type": {"type": "string"},
        "difficulty": {"type": "string"},
        "options": {"type": "array", "items": {"type": "string"}},
        "correct_answer": {"type": "string"},
        "explanation": {"type": "string"},
    },
    "required": [
        "title", "content", "question_type", "difficulty",
        "options", "correct_answer", "explanation"
    ],
}


def question_set_schema(*, max_items: int = 10) -> dict:
    return {
        "type": "object",
        "properties": {
            "questions": {
                "type": "array",
                "items": QUESTION_ITEM_SCHEMA,
            }
        },
        "required": ["questions"],
    }

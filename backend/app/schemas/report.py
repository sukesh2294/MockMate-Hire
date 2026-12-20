from typing import Dict, List

from pydantic import BaseModel, ConfigDict


class ScoreHistoryItem(BaseModel):
    question: str
    score: int


class ReportRead(BaseModel):
    id: str
    name: str
    role: str
    interviewDate: str
    overall_score: int
    recommendation: str
    strengths: List[str]
    weaknesses: List[str]
    suggestions: List[str]
    scores: Dict[str, int]
    score_history: List[ScoreHistoryItem]

    model_config = ConfigDict(from_attributes=True)

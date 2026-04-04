from pydantic import BaseModel
from typing import List, Dict, Optional

class InteractionLog(BaseModel):
    concept_id: str
    action: str   # "view", "like", "time_spent"
    value: Optional[float] = None

class ProgressUpdate(BaseModel):
    concept_id: str
    status: str   # "not_started", "in_progress", "completed"
    score: float = 0.0
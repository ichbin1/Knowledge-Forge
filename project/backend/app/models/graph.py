from pydantic import BaseModel
from typing import List, Optional

class GraphNode(BaseModel):
    id: str
    label: str
    cluster: Optional[int] = None
    x: Optional[float] = None
    y: Optional[float] = None

class GraphLink(BaseModel):
    source: str
    target: str
    weight: float

class GraphData(BaseModel):
    nodes: List[GraphNode]
    links: List[GraphLink]
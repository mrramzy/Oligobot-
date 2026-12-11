"""
OLIGOBOT WebApp - Entity Graph Adapter
Wraps root EntityExtractor / entity_index.json for query context and graph visualization.
"""

from typing import Any, Dict, List, Optional


class EntityGraph:
    """Adapter around OLIGOBOT's EntityExtractor."""

    def __init__(self):
        self._extractor = None
        self._init_attempted = False

    def _get_extractor(self):
        if self._init_attempted:
            return self._extractor
        self._init_attempted = True
        try:
            from entity_extractor import get_entity_extractor
            self._extractor = get_entity_extractor()
        except Exception:
            self._extractor = None
        return self._extractor

    async def get_context(
        self,
        query: str,
        search_results: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        extractor = self._get_extractor()
        if not extractor:
            return {"entities": [], "relationships": []}

        matched: List[Dict[str, Any]] = []
        q_lower = query.lower()
        for eid, edata in list(extractor.entities.items())[:2000]:
            name = str(edata.get("name", ""))
            if name and name.lower() in q_lower:
                matched.append({
                    "id": eid,
                    "name": name,
                    "type": edata.get("category", "OTHER"),
                    "description": edata.get("description", ""),
                })
                if len(matched) >= 10:
                    break

        return {"entities": matched, "relationships": []}

    async def get_entity(self, entity_id: str) -> Optional[Dict[str, Any]]:
        extractor = self._get_extractor()
        if not extractor:
            return None
        entity = extractor.entities.get(entity_id)
        if not entity:
            return None
        return {"id": entity_id, **entity}

    async def get_graph(self, entity_id: str, depth: int = 2) -> Dict[str, Any]:
        extractor = self._get_extractor()
        if not extractor:
            return {"nodes": [], "edges": []}

        visited = set()
        nodes: List[Dict[str, Any]] = []
        edges: List[Dict[str, Any]] = []
        frontier = {entity_id}

        for _ in range(depth):
            next_frontier = set()
            for eid in frontier:
                if eid in visited:
                    continue
                visited.add(eid)
                edata = extractor.entities.get(eid)
                if edata:
                    nodes.append({"id": eid, "label": edata.get("name", eid), "category": edata.get("category", "OTHER")})
                for rel in extractor.relationships:
                    src = rel.get("source")
                    tgt = rel.get("target")
                    if src == eid or tgt == eid:
                        edges.append(rel)
                        other = tgt if src == eid else src
                        if other and other not in visited:
                            next_frontier.add(other)
            frontier = next_frontier

        return {"nodes": nodes, "edges": edges}

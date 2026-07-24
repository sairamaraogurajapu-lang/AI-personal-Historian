import math
import logging
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional, Tuple
from ai_engine.vector_index.faiss import cosine_similarity

logger = logging.getLogger("app.ai_engine.event_detection.clustering")

class EventDetectorConfig:
    """Configurable hyperparameters for automatic event detection and clustering."""
    def __init__(
        self,
        max_day_gap: int = 3,
        min_memories_per_event: int = 2,
        location_weight: float = 0.30,
        tag_weight: float = 0.25,
        entity_weight: float = 0.25,
        semantic_weight: float = 0.20,
        similarity_threshold: float = 0.40
    ):
        self.max_day_gap = max_day_gap
        self.min_memories_per_event = min_memories_per_event
        self.location_weight = location_weight
        self.tag_weight = tag_weight
        self.entity_weight = entity_weight
        self.semantic_weight = semantic_weight
        self.similarity_threshold = similarity_threshold

class EventClusterer:
    """
    Modular Event Detection Engine grouping related memories into cohesive life events
    (e.g., vacations, graduations, internships, birthdays) based on date proximity,
    GPS/location similarity, named entities, tags, and embedding vectors.
    """

    @staticmethod
    def _parse_date(date_val: Any) -> Optional[date]:
        if isinstance(date_val, date) and not isinstance(date_val, datetime):
            return date_val
        if isinstance(date_val, datetime):
            return date_val.date()
        if isinstance(date_val, str):
            try:
                return datetime.strptime(date_val[:10], "%Y-%m-%d").date()
            except Exception:
                pass
        return None

    @staticmethod
    def _jaccard_similarity(set_a: set, set_b: set) -> float:
        if not set_a or not set_b:
            return 0.0
        intersection = len(set_a.intersection(set_b))
        union = len(set_a.union(set_b))
        return intersection / union if union > 0 else 0.0

    @staticmethod
    def _calculate_memory_similarity(
        mem1: Dict[str, Any],
        mem2: Dict[str, Any],
        config: EventDetectorConfig
    ) -> float:
        d1 = EventClusterer._parse_date(mem1.get("date"))
        d2 = EventClusterer._parse_date(mem2.get("date"))

        if not d1 or not d2:
            return 0.0

        day_diff = abs((d1 - d2).days)
        if day_diff > config.max_day_gap:
            return 0.0

        # Date proximity score (linear decay over max_day_gap)
        date_proximity = 1.0 - (day_diff / max(1, config.max_day_gap + 1))

        # 1. Location similarity
        loc1 = (mem1.get("location") or "").lower().strip()
        loc2 = (mem2.get("location") or "").lower().strip()
        loc_score = 0.0
        if loc1 and loc2:
            loc_score = 1.0 if (loc1 in loc2 or loc2 in loc1) else 0.0

        # 2. Tag & Keyword similarity
        tags1 = set([t.lower() for t in (mem1.get("tags") or []) + (mem1.get("keywords") or [])])
        tags2 = set([t.lower() for t in (mem2.get("tags") or []) + (mem2.get("keywords") or [])])
        tag_score = EventClusterer._jaccard_similarity(tags1, tags2)

        # 3. Named Entities similarity (people, places)
        ent1_dict = mem1.get("named_entities") or {}
        ent2_dict = mem2.get("named_entities") or {}

        people1 = set([p.lower() for p in ent1_dict.get("people", [])])
        people2 = set([p.lower() for p in ent2_dict.get("people", [])])
        places1 = set([p.lower() for p in ent1_dict.get("places", [])])
        places2 = set([p.lower() for p in ent2_dict.get("places", [])])

        entity_score = max(
            EventClusterer._jaccard_similarity(people1, people2),
            EventClusterer._jaccard_similarity(places1, places2)
        )

        # 4. Semantic vector embedding similarity
        v1 = mem1.get("embedding")
        v2 = mem2.get("embedding")
        sem_score = 0.0
        if v1 and v2 and isinstance(v1, list) and isinstance(v2, list):
            sem_score = max(0.0, cosine_similarity(v1, v2))

        # Combined multi-signal similarity
        context_score = (
            config.location_weight * loc_score +
            config.tag_weight * tag_score +
            config.entity_weight * entity_score +
            config.semantic_weight * sem_score
        )

        total_score = date_proximity * (0.35 + 0.65 * context_score)
        return total_score

    @staticmethod
    def _infer_event_title_and_type(items: List[Dict[str, Any]]) -> Tuple[str, str]:
        """Infer clean title and event type for a cluster of memories."""
        all_tags = []
        all_locations = []
        all_people = []
        all_titles = []

        for item in items:
            all_tags.extend([t.lower() for t in (item.get("tags") or []) + (item.get("keywords") or [])])
            if item.get("location"):
                all_locations.append(item["location"])
            if item.get("title"):
                all_titles.append(item["title"])
            ent = item.get("named_entities") or {}
            all_people.extend(ent.get("people", []))

        combined_text = " ".join(all_tags + all_titles).lower()

        # Theme keyword matching
        if any(w in combined_text for w in ["vacation", "trip", "tour", "beach", "hotel", "flight", "resort"]):
            loc_str = all_locations[0] if all_locations else "Getaway"
            return f"{loc_str} Vacation", "vacation"

        if any(w in combined_text for w in ["graduation", "degree", "diploma", "convocation", "ceremony"]):
            return "Graduation Celebration", "graduation"

        if any(w in combined_text for w in ["birthday", "bday", "cake", "party"]):
            person = all_people[0] if all_people else "Special"
            return f"{person}'s Birthday", "birthday"

        if any(w in combined_text for w in ["internship", "offer letter", "office", "sprint", "meeting"]):
            return "Internship & Career Milestone", "work"

        if any(w in combined_text for w in ["wedding", "marriage", "reception"]):
            return "Wedding Celebration", "celebration"

        # Fallback titles
        if all_locations:
            return f"Trip to {all_locations[0]}", "trip"
        elif all_titles:
            return f"Event: {all_titles[0]}", "event"
        else:
            return "Personal History Event", "event"

    @staticmethod
    def cluster_memories(
        memories: List[Dict[str, Any]],
        config: Optional[EventDetectorConfig] = None
    ) -> List[Dict[str, Any]]:
        """
        Group a list of memories into event clusters using agglomerative single-linkage clustering.
        """
        if not memories:
            return []

        if config is None:
            config = EventDetectorConfig()

        # Sort memories chronologically
        valid_memories = [m for m in memories if EventClusterer._parse_date(m.get("date")) is not None]
        valid_memories.sort(key=lambda m: EventClusterer._parse_date(m.get("date")))

        n = len(valid_memories)
        if n == 0:
            return []

        parent = list(range(n))

        def find(i):
            if parent[i] == i:
                return i
            parent[i] = find(parent[i])
            return parent[i]

        def union(i, j):
            root_i = find(i)
            root_j = find(j)
            if root_i != root_j:
                parent[root_i] = root_j

        # Pairwise clustering comparison
        for i in range(n):
            for j in range(i + 1, n):
                score = EventClusterer._calculate_memory_similarity(valid_memories[i], valid_memories[j], config)
                if score >= config.similarity_threshold:
                    union(i, j)

        clusters_map: Dict[int, List[Dict[str, Any]]] = {}
        for i in range(n):
            root = find(i)
            if root not in clusters_map:
                clusters_map[root] = []
            clusters_map[root].append(valid_memories[i])

        events = []
        for cluster_items in clusters_map.values():
            if len(cluster_items) < config.min_memories_per_event:
                continue

            dates = [EventClusterer._parse_date(item.get("date")) for item in cluster_items]
            dates = [d for d in dates if d is not None]
            start_d = min(dates)
            end_d = max(dates)

            title, event_type = EventClusterer._infer_event_title_and_type(cluster_items)

            # Extract common locations, tags, and entities
            locs = list(set([item["location"] for item in cluster_items if item.get("location")]))
            tags = list(set([t for item in cluster_items for t in (item.get("tags") or [])]))

            events.append({
                "title": title,
                "description": f"Automatically grouped event containing {len(cluster_items)} related memories.",
                "event_type": event_type,
                "start_date": start_d.isoformat(),
                "end_date": end_d.isoformat(),
                "location": locs[0] if locs else "",
                "tags": tags,
                "memories": cluster_items,
                "memory_count": len(cluster_items)
            })

        events.sort(key=lambda e: e["start_date"], reverse=True)
        return events

from __future__ import annotations

from typing import Dict, List

import faiss
import numpy as np

from models.embeddings import EmbeddingModel


class Deduplicator:
    """Removes near-duplicate observations using embeddings + FAISS."""

    def __init__(self, similarity_threshold: float = 0.85) -> None:
        self.embedder = EmbeddingModel()
        self.similarity_threshold = similarity_threshold

    def deduplicate(self, observations: List[Dict[str, object]]) -> List[Dict[str, object]]:
        if len(observations) <= 1:
            return observations

        texts = [
            f"{obs.get('area', 'Not Available')} :: "
            f"{obs.get('inspection_observation', obs.get('observation', ''))} :: "
            f"{obs.get('thermal_data', '')}"
            for obs in observations
        ]
        vectors = self.embedder.embed(texts)
        if vectors.size == 0:
            return observations

        dim = vectors.shape[1]
        index = faiss.IndexFlatIP(dim)
        index.add(vectors)
        sim, idx = index.search(vectors, 5)

        keep = np.ones(len(observations), dtype=bool)
        for i in range(len(observations)):
            for neighbor_rank in range(1, idx.shape[1]):
                j = idx[i, neighbor_rank]
                if j < 0 or i == j:
                    continue
                if sim[i, neighbor_rank] >= self.similarity_threshold and j > i:
                    keep[j] = False
        return [obs for i, obs in enumerate(observations) if keep[i]]

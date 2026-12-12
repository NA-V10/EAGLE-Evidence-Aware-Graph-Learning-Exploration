"""Vector storage for Orion."""

import math


class VectorStore:
    """Stores embeddings and answers nearest-neighbour queries."""

    def search(self, vector, k=5):
        """Return the k most similar items."""
        return sorted(self._items, key=lambda item: -cosine(vector, item))[:k]


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b)) / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))

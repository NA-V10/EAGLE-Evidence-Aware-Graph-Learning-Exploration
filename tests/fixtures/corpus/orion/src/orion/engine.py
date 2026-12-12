"""Query engine: plans and executes searches."""

from orion.store import VectorStore
from .store import cosine


class QueryEngine:
    """Executes user queries against the VectorStore."""

    def __init__(self):
        self.store = VectorStore()

    def run(self, vector):
        return self.store.search(vector)

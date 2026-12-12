"""Entity resolution and alias management.

Policy (conservative by design):
1. Same id                                   -> same entity (merge attributes, aliases, evidence).
2. Same external identifier (e.g. python qualname, URI) -> merge.
3. Exact normalized name/alias match, compatible types, exactly ONE candidate -> merge.
4. Fuzzy similarity >= ``review_threshold``  -> MergeProposal for human review; NOT merged.
Ambiguous exact matches (several candidates) also become proposals.

Blocking: candidates are found through a normalized-token inverted index, so resolution is
O(candidates) rather than O(all entities).
"""

from __future__ import annotations

from difflib import SequenceMatcher

from pydantic import BaseModel

from eagle.ids import normalize_name
from eagle.knowledge.models import Entity

GENERIC_TYPES = {"Concept", "Entity", "Unknown", ""}


def types_compatible(a: str, b: str) -> bool:
    return a == b or a in GENERIC_TYPES or b in GENERIC_TYPES


def name_similarity(a: str, b: str, floor: float = 0.0) -> float:
    """max(token Jaccard, difflib ratio). With ``floor``, skips the expensive ratio when cheap upper
    bounds (length ratio, real_quick_ratio, quick_ratio) show it cannot exceed ``floor``."""
    na, nb = normalize_name(a), normalize_name(b)
    if not na or not nb:
        return 0.0
    ta, tb = set(na.split()), set(nb.split())
    jacc = len(ta & tb) / len(ta | tb)
    if floor and jacc < floor:
        if 2 * min(len(na), len(nb)) / (len(na) + len(nb)) < floor:
            return jacc
        sm = SequenceMatcher(None, na, nb)
        if sm.real_quick_ratio() < floor or sm.quick_ratio() < floor:
            return jacc
        return max(jacc, sm.ratio())
    return max(jacc, SequenceMatcher(None, na, nb).ratio())


class MergeProposal(BaseModel):
    keep_id: str
    merge_id: str
    keep_name: str
    merge_name: str
    score: float
    reason: str
    status: str = "pending"  # pending | approved | rejected


class EntityResolver:
    def __init__(self, review_threshold: float = 0.88) -> None:
        self.entities: dict[str, Entity] = {}
        self.redirect: dict[str, str] = {}  # merged id -> canonical id
        self._by_name: dict[str, set[str]] = {}
        self._by_ext: dict[str, str] = {}
        self._by_token: dict[str, set[str]] = {}
        self.proposals: dict[tuple[str, str], MergeProposal] = {}
        self.review_threshold = review_threshold

    # ------------------------------------------------------------------ public
    def canonical(self, eid: str) -> str:
        seen = set()
        while eid in self.redirect and eid not in seen:
            seen.add(eid)
            eid = self.redirect[eid]
        return eid

    def add(self, ent: Entity) -> str:
        """Add/merge an entity; return its canonical id."""
        cid = self.canonical(ent.id)
        if cid in self.entities:
            self._merge_into(self.entities[cid], ent)
            return cid
        for k, v in ent.external_ids.items():
            hit = self._by_ext.get(f"{k}:{v}")
            if hit:
                return self._absorb(hit, ent, reason=f"external id {k}")
        cands = self._exact_candidates(ent)
        if len(cands) == 1:
            return self._absorb(next(iter(cands)), ent, reason="exact name/alias")
        self._insert(ent)
        for n in self._names(ent):
            for cid in self._by_name.get(n, set()) - {ent.id} - cands:
                if cid in self.entities and not types_compatible(self.entities[cid].type, ent.type):
                    self._propose(cid, ent.id, 1.0, f"exact name, different types "
                                                    f"({self.entities[cid].type} vs {ent.type}) — possibly the same thing, or one implements the other")
        if len(cands) > 1:
            for c in cands:
                self._propose(c, ent.id, 1.0, "ambiguous exact name match")
        else:
            self._fuzzy_proposals(ent)
        return ent.id

    def approve(self, keep_id: str, merge_id: str) -> None:
        """Apply a reviewed merge proposal."""
        keep, merge = self.canonical(keep_id), self.canonical(merge_id)
        if keep == merge:
            return
        self._merge_into(self.entities[keep], self.entities.pop(merge))
        self.redirect[merge] = keep
        for key in ((keep_id, merge_id), (merge_id, keep_id)):
            if key in self.proposals:
                self.proposals[key].status = "approved"
        self._index(self.entities[keep])

    # ------------------------------------------------------------------ internals
    def _names(self, e: Entity) -> set[str]:
        names = {normalize_name(e.name), *(normalize_name(a) for a in e.aliases)}
        return {n for n in names if n}

    def _exact_candidates(self, ent: Entity) -> set[str]:
        out: set[str] = set()
        for n in self._names(ent):
            for cid in self._by_name.get(n, ()):
                if types_compatible(self.entities[cid].type, ent.type):
                    out.add(cid)
        return out

    def _fuzzy_proposals(self, ent: Entity) -> None:
        cands: set[str] = set()
        for n in self._names(ent):
            for key in self._block_keys(n):
                cands |= self._by_token.get(key, set())
        cands.discard(ent.id)
        for cid in sorted(cands)[:100]:
            other = self.entities[cid]
            if not types_compatible(other.type, ent.type):
                continue
            s = name_similarity(other.name, ent.name, floor=self.review_threshold)
            if s >= self.review_threshold:
                self._propose(cid, ent.id, s, "fuzzy name similarity")

    def _propose(self, keep: str, merge: str, score: float, reason: str) -> None:
        if (keep, merge) in self.proposals or (merge, keep) in self.proposals:
            return
        self.proposals[(keep, merge)] = MergeProposal(
            keep_id=keep, merge_id=merge, keep_name=self.entities[keep].name,
            merge_name=self.entities[merge].name, score=round(score, 3), reason=reason)

    def _absorb(self, cid: str, ent: Entity, reason: str) -> str:
        self._merge_into(self.entities[cid], ent)
        if ent.id != cid:
            self.redirect[ent.id] = cid
        self._index(self.entities[cid])
        return cid

    def _insert(self, ent: Entity) -> None:
        self.entities[ent.id] = ent.model_copy(deep=True)
        self._index(self.entities[ent.id])

    def _index(self, e: Entity) -> None:
        for n in self._names(e):
            self._by_name.setdefault(n, set()).add(e.id)
            for key in self._block_keys(n):
                self._by_token.setdefault(key, set()).add(e.id)
        for k, v in e.external_ids.items():
            self._by_ext.setdefault(f"{k}:{v}", e.id)

    @staticmethod
    def _block_keys(normalized: str) -> set[str]:
        """Blocking keys: whole tokens (len > 2) plus 4-char token prefixes (catches plural/suffix variants)."""
        keys: set[str] = set()
        for tok in normalized.split():
            if len(tok) > 2:
                keys.add(tok)
                keys.add("p:" + tok[:4])
        return keys

    @staticmethod
    def _merge_into(target: Entity, src: Entity) -> None:
        if src.name != target.name and src.name not in target.aliases:
            target.aliases.append(src.name)
        for a in src.aliases:
            if a != target.name and a not in target.aliases:
                target.aliases.append(a)
        for ev in src.evidence_ids:
            if ev not in target.evidence_ids:
                target.evidence_ids.append(ev)
        if target.type in GENERIC_TYPES and src.type not in GENERIC_TYPES:
            target.type = src.type
        if not target.description and src.description:
            target.description = src.description
        for k, v in src.external_ids.items():
            target.external_ids.setdefault(k, v)
        if target.attributes.get("external") and not src.attributes.get("external"):
            target.attributes.pop("external", None)
        for k, v in src.attributes.items():
            if k != "external":
                target.attributes.setdefault(k, v)

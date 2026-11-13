"""Fresh retrieval -> filtering/lookup -> frozen router -> answer or VLM failure.

No ground-truth argument exists on the serving path. For benchmarking, the evaluator
can reuse the VLM call made on an escalated query for its paired always-VLM baseline.
"""
from time import perf_counter
from geocache.router.signals import trust_signals


class GeoCache:
    def __init__(self, search, metadata, spec, score_model, policy, vlm):
        if score_model.payload["spec_id"] != spec.identity or policy["spec_id"] != spec.identity or policy["model_id"] != score_model.identity:
            raise ValueError("retrieval, score and cutoff artifacts do not match")
        threshold = policy["threshold"]
        if threshold is not None:
            import math
            if not math.isfinite(threshold):
                raise ValueError("threshold must be finite or null (escalate all)")
        self.search, self.metadata, self.spec = search, metadata, spec
        self.score_model, self.policy, self.vlm = score_model, policy, vlm

    def retrieve(self, query):
        scores, rows, times = self.search.search(query)
        start = perf_counter()
        candidates, filtering = self.metadata.candidates(scores, rows, query, self.spec)
        times["lookup_s"] = perf_counter() - start
        start = perf_counter()
        signals, score = None, None
        if filtering["complete"]:
            signals = trust_signals(candidates, self.spec, self.score_model.gev)
            score = self.score_model.score(signals)
        times["router_s"] = perf_counter() - start
        return {"candidates": candidates, "filtering": filtering, "signals": signals,
                "score": score, "timings": times}

    def predict(self, query):
        start = perf_counter()
        retrieval = self.retrieve(query)
        threshold, score = self.policy["threshold"], retrieval["score"]
        accepted = threshold is not None and score is not None and score >= threshold
        overhead = perf_counter() - start if retrieval["timings"]["retrieval_mode"] == "live" else None
        fallback = None
        if accepted:
            answer, route, reason = retrieval["candidates"][0].gps, "retrieval", "score_above_cutoff"
        else:
            reason = "insufficient_candidates" if score is None else "below_cutoff_or_no_feasible_cutoff"
            fallback = self.vlm.predict(query) if self.vlm is not None else None
            answer = fallback.gps if fallback is not None else None
            route = "vlm" if answer is not None else "unresolved"
        return {**retrieval, "answer": answer, "route": route, "reason": reason,
                "vlm_result": fallback, "overhead_s": overhead,
                "total_s": None if overhead is None else overhead + (fallback.elapsed_s if fallback else 0.0)}

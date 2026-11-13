"""Per-query JSONL and explicit cost accounting; unknown costs stay unknown."""
from dataclasses import dataclass
import json
import math


class JsonlRecorder:
    def __init__(self, path):
        self.stream = open(path, "x", encoding="utf-8")

    def write(self, record):
        self.stream.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
        self.stream.flush()

    def close(self):
        self.stream.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


@dataclass(frozen=True)
class CostRates:
    cpu_usd_per_s: object = None
    embedding_usd_per_s: object = None
    vlm_usd_per_s: object = None
    input_usd_per_million: object = None
    output_usd_per_million: object = None
    incremental_setup_usd_per_query: float = 0.0

    def __post_init__(self):
        for value in self.__dict__.values():
            if value is not None and (not math.isfinite(value) or value < 0):
                raise ValueError("cost rates must be nonnegative finite values, or unknown")
        if (self.input_usd_per_million is None) != (self.output_usd_per_million is None):
            raise ValueError("supply both token rates")
        if self.vlm_usd_per_s is not None and self.input_usd_per_million is not None:
            raise ValueError("choose wall-time or token VLM pricing, not both")

    def retrieval(self, times, include_router=True):
        if self.cpu_usd_per_s is None or self.embedding_usd_per_s is None or times.get("embed_s") is None or times.get("search_s") is None:
            return None
        return (times["embed_s"] * self.embedding_usd_per_s
                + (times["search_s"] + times["lookup_s"] + (times["router_s"] if include_router else 0)) * self.cpu_usd_per_s
                + self.incremental_setup_usd_per_query)

    def vlm(self, result):
        if self.vlm_usd_per_s is not None:
            return result.elapsed_s * self.vlm_usd_per_s
        if self.input_usd_per_million is not None and result.prompt_tokens is not None and result.completion_tokens is not None:
            return (result.prompt_tokens * self.input_usd_per_million
                    + result.completion_tokens * self.output_usd_per_million) / 1e6
        return None


def sum_known(values):
    values = list(values)
    return None if any(x is None for x in values) else sum(values)

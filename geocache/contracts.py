"""Small shared contracts for the additive framework draft (no model imports)."""
from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path


def coordinates(lat, lon):
    if isinstance(lat, bool) or isinstance(lon, bool):
        raise ValueError("coordinates must be numbers, not booleans")
    lat, lon = float(lat), float(lon)
    if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("coordinates must be finite latitude/longitude in degrees")
    return lat, lon


def km(a, b):
    """Great-circle distance; longitude wrapping is handled by the sine term."""
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(min(1.0, max(0.0, h))))


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path, value):
    """Refuse overwrite; result folders must already exist."""
    with open(path, "x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


@dataclass(frozen=True)
class Query:
    query_id: str
    photographer: str
    image_path: str = ""

    def __post_init__(self):
        if not self.query_id or not self.photographer:
            raise ValueError("query id and photographer are required")

    @property
    def photo_id(self):
        return Path(self.query_id).stem.split("_", 1)[0]


@dataclass(frozen=True)
class Candidate:
    row: int
    similarity: float
    lat: float
    lon: float
    photo_id: str
    photographer: str

    @property
    def gps(self):
        return self.lat, self.lon


@dataclass(frozen=True)
class RetrievalSpec:
    index_id: str
    filter_policy: str = "photographer"
    top_k: int = 20
    agreement_k: int = 10
    radius_km: float = 25.0
    norm_squared: float = 3.0

    def __post_init__(self):
        if not self.index_id or self.filter_policy not in {"none", "own", "photographer"}:
            raise ValueError("provide an index identity and none/own/photographer policy")
        if not 2 <= self.agreement_k <= self.top_k:
            raise ValueError("require 2 <= agreement_k <= top_k")
        if not math.isfinite(self.radius_km) or self.radius_km <= 0 or self.norm_squared <= 0 or not math.isfinite(self.norm_squared):
            raise ValueError("radius and squared embedding norm must be positive and finite")

    @property
    def identity(self):
        return fingerprint(asdict(self))

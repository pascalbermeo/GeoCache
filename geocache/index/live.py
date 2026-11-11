"""Single-photo adapter over existing G3 functions; imports GPU dependencies on use."""
from time import perf_counter


class LiveG3Search:
    def __init__(self, g3_code, checkpoint, index_path, metadata, queries, spec,
                 device="cuda", threads=4):
        import faiss
        from geocache.index.g3_search import load_model
        if threads < 1:
            raise ValueError("threads must be positive")
        faiss.omp_set_num_threads(threads)
        start = perf_counter()
        self.index = faiss.read_index(index_path)
        if self.index.ntotal != len(metadata) or self.index.d != 2304 or self.index.metric_type != faiss.METRIC_INNER_PRODUCT:
            raise ValueError("expected G3 inner-product index aligned with all metadata rows")
        self.model = load_model(g3_code, checkpoint, device)
        self.device = device
        self.setup_s = perf_counter() - start
        # Count globally, so filtering a deep search retains k wherever k exist.
        # IDs are counted separately as a conservative bound, matching Jay's branch.
        from collections import Counter
        own, authors = Counter(metadata.photo_ids), Counter(metadata.photographers)
        self.depths = {}
        for q in queries:
            excluded = own[q.photo_id] if spec.filter_policy != "none" else 0
            if spec.filter_policy == "photographer":
                excluded += authors[q.photographer]
            self.depths[q.query_id] = min(len(metadata), spec.top_k + excluded)

    def search(self, query):
        import numpy as np
        import torch
        from PIL import Image
        from geocache.index.g3_search import embed_batch
        def sync():
            if str(self.device).startswith("cuda"):
                torch.cuda.synchronize(self.device)
        sync()
        start = perf_counter()
        with Image.open(query.image_path) as image, torch.no_grad():
            pixels = self.model.vision_processor(images=image.convert("RGB"), return_tensors="pt")["pixel_values"].reshape(-1, 224, 224).to(self.device)
            vector = embed_batch(self.model, pixels).cpu().numpy().astype(np.float32)
        sync()
        embed_s = perf_counter() - start
        start = perf_counter()
        scores, rows = self.index.search(vector, self.depths[query.query_id])
        return scores[0], rows[0], {"embed_s": embed_s, "search_s": perf_counter() - start,
                                   "retrieval_mode": "live"}

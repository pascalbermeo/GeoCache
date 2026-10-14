"""Router: decides from cheap retrieval signals whether to answer from the index or call the VLM.

Proposal section 3, item 3 (p2). Score: top-1 similarity, a ratio test, geographic agreement of
the top-k coordinates, and a GEV match probability. Cutoff: conformal risk control.
"""

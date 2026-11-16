# AI-use log: Zixuan Weng

One entry per working session, newest last. Format: `README.md` in this folder.

## 2026-11-15: Task 2, the always-VLM baseline

- **Tool:** OpenAI Codex, [ChatGPT](https://chatgpt.com/).
- **Context:** GeoCache framework; G3's pinned Im2GPS3k and YFCC4k photo manifests; PACE ICE.

### Round 1 (prompt excerpt)

> 你先跑一下task2把，用qwen3-vl。

Codex staged the benchmark photos, created a separate environment for vLLM 0.11.2,
and implemented the coordinate and timing benchmark. PACE job 7061871 passed the
24-image smoke test and returned valid coordinates for all 7,533 queries. It
verified the query IDs and recorded wall time and accuracy separately. The
portable staging recipe and artifacts are on `zixuan/task2-vlm-baseline`.

### In your own words

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**

## 2026-11-16: Task 3, router calibration

- **Tool:** OpenAI Codex, [ChatGPT](https://chatgpt.com/).
- **Context:** the photographer split from Jay's PR #8, Jay's November 10 YFCC4k
  arrays, rerun Im2GPS3k retrieval arrays, MP16-Pro coordinates, and Task 2 predictions.

### Round 1

> 继续啊，执行task3

Codex matched retrieval and VLM predictions by query ID, reused the project's
fixed-grid calibration code, and evaluated both routers and the oracle in PACE
job 7116423. It cross-checked the bound numerically, verified the YFCC4k exclusions,
and rendered the risk–coverage figure. The results were measured offline; they
do not establish an IID risk guarantee or end-to-end savings. The evaluation
recipe and artifacts are on `zixuan/task3-router-calibration`.

### In your own words

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**

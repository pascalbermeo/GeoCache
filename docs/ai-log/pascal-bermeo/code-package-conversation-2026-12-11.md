# Final Project Code Package

**PB-2026-12-11-CODE-PACKAGE-ASSESSMENT** · December 11, 2026 · [Audit](work-conversation-audit-2026-12-11.md) · [Interactions](../pascal-bermeo.md) · [Code contributions](code-contributions.md) · [Revisions](revisions.md)

This is a redacted copy of the three rounds in Pascal’s separate December 11 assessment record, version 1. The original remained separate during that conversation at Pascal’s request. This copy was added later for the log audit. Statements about repository status, preparation and future appending below describe the earlier session. Public paths and citations refer to the snapshot inspected then. Private file destinations have been replaced by labeled omissions. “Exact” applies only to the remaining text. A reply prepared for delivery is not independent evidence of its final wording.

The Word document was a separate deliverable. The package and upstream size measurements below were reported in that session and were not repeated for this audit.

## Interactions entry — 2026-12-11 (America/New_York)
Session: PB-2026-12-11-CODE-PACKAGE-ASSESSMENT
Task: Interpret final code-package requirements and assess minimum remaining work.
Tool: ChatGPT Work / Codex, GPT-6 family (exact variant unavailable), https://chatgpt.com/ ; GitHub connector; local PDF text extraction and checksum comparison. Two read-only delegated reviews addressed interpretation and execution prerequisites.
Inspected repository: pascalbermeo/GeoCache, main at e16de0e988976da3bbbf4bfcd0025d7008674392.

### Supplied context (summary, not verbatim)
Pascal supplied project AGENTS instructions governing source precedence, read-before-change discipline, attribution, exact/clearly labeled AI records, evidence limits, and concise communication. The current request explicitly prohibits repository edits, including log edits. Source documents and an attached copy of CS6220_COURSE_Code_Package_Instructions.pdf were available. Older conversation memories were treated as orientation, not current repository evidence.

### Round 1 — user prompt (exact)
We are nearing the end of the project and I will now need your help to prepare the last deliverable: the final project code package. Please check the Sources' file "CS6220_COURSE_Code_Package_Instructions.pdf" with the instructions. I also provide those instructions here as a PDF for your reference: @CS6220_COURSE_Code_Package_Instructions.pdf.

You will need to help me walk through understanding what all of the requirements demand (source code, executable code, README, etc.) and whether our code packaging submission should follow the first set of guidelines or the second one... Additionally, just a heads up that I will be taking care of getting the zip file, etc. For now visit the repository and help me assess what needs to be done... A final note: I really want to keep most of the repository untouched given that we already submitted the final report (which also required a README wlakthhrough, etc.). Can we accomplish what this assignment asks while following this requirement?

Do not edit anything from the repository right now, we are simply assessing how we can tackle this final assignment. Thanks.

### Visible assistant progress replies (exact)
1. I’ll read the packaging instructions and review the repository, then explain which guidelines apply and what, if anything, needs to be added. I’ll keep the repository unchanged, including the AI logs, for this assessment.
2. The instructions give a GitHub alternative: a Word document with separate links to the source code, runnable code, and README. GeoCache already has substantial coverage of all three. I’m checking the execution guides for any packaging gaps, particularly inputs that live outside GitHub, so the remaining work can stay small.
3. I found one practical issue to explain in the submission guide: some runners check Git history, which GitHub’s “Download ZIP” does not include. We can document that those runs require a Git clone without changing the code. The remaining work appears to be a short guide to the existing files, execution prerequisites, and reused open-source components.

### Final response prepared for delivery (exact)
**Yes—we can meet the assignment with a small amount of submission documentation while keeping the existing code, results, and main README unchanged.** I have not edited the repository.

I read the one-page code-package instructions [REDACTED_PRIVATE_ARTIFACT_LINK] and reviewed GeoCache’s `main` branch at [`e16de0e`](https://github.com/pascalbermeo/GeoCache/tree/e16de0e988976da3bbbf4bfcd0025d7008674392), including the README, execution guides, relevant code, recent history, and AI records.

**The first set of requirements should lead our submission.** GeoCache contains original integration, routing, measurement, and analysis code alongside reused systems. It is more than an evaluation of someone else’s unmodified package.

However, the PDF does **not** explicitly describe the two sets as mutually exclusive. Because we also evaluate existing components, I recommend covering the second set through a compact supplementary inventory. This requires documentation, not changes to the implementation.

| Requirement | What it means for GeoCache | Current position |
|---|---|---|
| **Source code** | The human-readable Python and shell files implementing the project. | Already present in [`geocache/`](https://github.com/pascalbermeo/GeoCache/tree/e16de0e988976da3bbbf4bfcd0025d7008674392/geocache), `analysis/`, and `scripts/`. |
| **Executable code** | Programs the reviewer can run, with the necessary commands, environments, and inputs explained. | Existing Python entry points and Slurm runners cover evaluation, measurements, and the live cascade. |
| **README** | A guide explaining the project, its files, prerequisites, and how to run it. | The [existing README](https://github.com/pascalbermeo/GeoCache/blob/e16de0e988976da3bbbf4bfcd0025d7008674392/README.md) already provides the walkthrough and links to detailed guides. It does not need rewriting. |
| **Open-source packages**, under the conditional second set | URLs, descriptions, programming languages, and package sizes in lines of code. | References already exist, but we should assemble one inventory and obtain the required line counts for the packages covered. |
| **Datasets**, under the second set | Explain what data was used and its role. | [`data/README.md`](https://github.com/pascalbermeo/GeoCache/blob/e16de0e988976da3bbbf4bfcd0025d7008674392/data/README.md) provides substantial coverage. The submission can briefly identify Im2GPS3k, YFCC4k, and MP16-Pro and link to it. |
| **Performance measurement tools and hosting URLs**, under the second set | Identify the tools/scripts used to measure performance and explain where the project is hosted. | Measurement and analysis code already exists; add a short mapping to the relevant scripts and GitHub links. |

For **“executable code,”** the PDF does not define a required format. For this Python project, the reasonable interpretation is runnable scripts—not a requirement to build a Windows `.exe`. The same Python file can be both source code and executable code. We should identify specific entry points, such as those in the [Task 4 guide](https://github.com/pascalbermeo/GeoCache/blob/e16de0e988976da3bbbf4bfcd0025d7008674392/scripts/pace/task4/README.md) and [cascade guide](https://github.com/pascalbermeo/GeoCache/blob/e16de0e988976da3bbbf4bfcd0025d7008674392/scripts/pace/cascade/README.md), rather than provide only the repository homepage.

**Submission format is a separate choice from which requirements apply.** The instructions describe:

- **Project-directory submission:** compress the required materials, use the group-number prefix, and follow the final `<Group#.Code>` naming instruction—for example, `Group11.Code.zip`.
- **GitHub alternative:** submit a Word document containing a GitHub link for **each of the three main items**, “instead” of the project-directory ZIP. The course instructions also ask that the GitHub account remain live for two years.
- **One submission per team.**

The final generic compression sentence is slightly awkward alongside the explicit GitHub alternative, but it does not clearly require both submissions. For your GitHub-hosted project, the Word document is the most direct route described.

**The remaining work can be kept small:**

1. **Prepare a separate submission guide or Word document** mapping source code, executable entry points, and the existing README to their exact locations.
2. **Add the compact open-source/data/measurement inventory.** For line counts, identify the version counted and counting method; do not estimate them from memory.
3. **Explain execution prerequisites clearly.** Full runs need external models, the large index, photos, suitable hardware, and task-specific environments. Some saved-result analyses also need private evidence archives; the public aggregate tables alone do not recreate those inputs.
4. **Document one important ZIP limitation:** some runners check Git commits or extract frozen source from Git history. A GitHub “Download ZIP” omits that history. The guide can direct those runs to a Git clone at the submitted commit, preserving the existing scripts.
5. **Before submission, verify the chosen links and a suitable lightweight execution check.** This review inspected the files; it did not rerun tests or experiments.

That separate guide can accompany your package or serve as the GitHub submission document. **No implementation overhaul, result changes, or repeat GPU experiments are indicated by this assessment.**

Your repository AI logs were also left unchanged. I prepared a separate append-ready record: GeoCache_Code_Package_Assessment_AI_Record_2026-12-11.md [REDACTED_PRIVATE_ARTIFACT_LINK].

### Reads and checks actually performed
- Extracted text of the one-page attached course instruction PDF. Compared its SHA-256 with the project-source copy: both 234b368b4a944df1a6d93fd2ff0b1f2d09b20a705dedbea71b635e3b28e872d9.
- Fetched repository metadata, main branch head, recursive tree (not truncated), and eight recent commits. Root AGENTS.md and README.md were initially fetched at default main, then branch identity was confirmed. Subsequent content reads pinned the commit above.
- Read root AGENTS.md and README.md; data/README.md; scripts/pace/README.md and requirements.txt; results/task6/README.md; docs/findings/tasks4-6-overview.md.
- Retrieved AI-log conventions and Pascal's interaction, code-contribution and revision files, reviewing the recent entries rather than claiming exhaustive historical transcript analysis. Reviewed recent Joseph entries and Zixuan's available record. No teammate records were reattributed.
- Read analysis/framework_draft.py, analysis/agreement_router.py, analysis/retrieval_vs_vlm.py and geocache/pipeline.py to establish actual code and callable entry points.
- Delegated execution review read scripts/pace/cascade/{README.md,cascade.sbatch,evaluate.py,retrieve.py}; scripts/pace/task4/{README.md,full.py}; scripts/pace/task5/{README.md,SOURCE_REPRODUCTION.md}; geocache/{pipeline.py,index/live.py}.
- Root independently read cascade.sbatch Git checks and the complete Task 5 SOURCE_REPRODUCTION.md.
- Separate interpretation review read the same course PDF.
- Read the file-saving instructions solely to preserve this separate record; wrote and saved this record outside the repository.

### Findings and limitations
General source/executable/README requirements should lead GeoCache's submission; conditional open-source testing requirements are not explicitly stated to replace them. A compact inventory covering the overlap is recommended. Python runnable entry points exist; the PDF does not define executable code as a compiled binary. GitHub Word links are an explicit alternative to project-directory submission, although the final generic compression sentence introduces mild wording tension. Git-dependent runners cannot all be executed unchanged from a plain Download ZIP. Existing guides describe external prerequisites, separate environments and private raw-evidence dependencies. No guarantee of standalone execution or complete reproducibility from the public snapshot was made.
No tests, benchmarks, model inference, upstream dependency line counts, downloads of datasets/models, or PACE jobs were executed. No full code correctness audit or exhaustive link validation was performed. The current main already includes the later live-cascade work and Qwen3-VL execution profile; older proposal/model references were not substituted for current evidence.

### Draft AI helpfulness
4/5, for Pascal to review. Strengths: checks current instructions and repository; distinguishes requirement category from delivery format; finds the concrete Git-history packaging dependency; proposes documentation-only work. Limits: does not validate a clean installation or compute upstream package sizes; instructor's undefined executable-code wording remains an interpretation.

### In Pascal's own words (not written by AI)
- Strategy:
- Critique:
- Learning rating, 1–5:

## Linked code-contributions entry — 2026-12-11
Session PB-2026-12-11-CODE-PACKAGE-ASSESSMENT. No implementation contribution. Read-only assessment of main at e16de0e988976da3bbbf4bfcd0025d7008674392. No generated or modified code incorporated into the repository; no commit, push or merge. Tool/model and draft helpfulness 4/5 as above. This separate record is documentation only.

## Linked revisions entry — 2026-12-11
Session PB-2026-12-11-CODE-PACKAGE-ASSESSMENT. No repository revisions. Proposed future additions are a separate packaging guide, conditional open-source inventory and execution/prerequisite clarifications. Existing README, source, results, historical records and teammate attribution preserved. Inspected code/docs and PDF as listed; no runtime tests or experiments. Tool/model and draft helpfulness 4/5 as above.

The three entries above are linked by the common session ID and are ready for later appending to Pascal's established three records when repository writes are authorized.



# Continuation: bookkeeping clarification and Word-document preparation

Repository status throughout: no edits, commits, pushes, merges, or configuration changes. These records remain separate and have NOT been appended to the repository. Tool: ChatGPT Work / Codex, GPT-6 family (exact variant unavailable), December 11, 2026, America/New_York.

## Round 2 — submitted presentation and bookkeeping scope

User prompt (exact):

Great! I provide here the final report presentation we submitted for the class: @group11_GeoCache_final.pdf. I thought that maybe it could be helpful (but maybe it is not, up to your assessment).



This is the approach I would like to follow:

- I will produce a Word Document with all the links to the information demanded/required.
- I will also upload a zip folder of the current directory.



Before we proceed, please assess whether you may need information from the final report presentation we submitted. Additionally, could you please clarify what you mean by the whole "cloning the repository because of commit history issues and zip compression"? I don't think that the commit history is an issue, when I talked with Professor Liu she told me that this deliverable was more like bookkeeping of the code and work (it will expire in 2 years, that is reason why the submission explicitly mentions that the GitHub must be active for at least 2 years)...



Do not do anything yet, with this new information, assess and create a plan of how we can proceed to complete this task.

Visible progress reply (exact):
I’ll review the submitted presentation for material we can reuse and adjust the plan around Professor Liu’s bookkeeping guidance. I won’t create submission files or change the repository.

Visible final reply (labeled summary): The submitted report is useful: slides 4 (upstream components/versions/URLs), 5 (data), 6 (code integration), 26 (README) and 28–30 (optional walkthrough). The assistant acknowledged overemphasizing cloning for a bookkeeping deliverable. ZIP files preserve current files, while clones also provide Git metadata needed by some future execution paths. Proposed a Word document with source/executable/README links, concise supporting inventory, a matching repository snapshot and reference checks, with Pascal preparing the ZIP. No files were written in that planning turn. No repository access was repeated; local PDF text extraction and a delegated conceptual review were used.

Draft helpfulness 4/5: adapted to the instructor clarification and reduced unnecessary execution scope; final grading expectations remain inferred from the PDF plus Pascal's report of the professor's guidance. No code contribution or repository revisions. Pascal's own-word strategy/critique/rating remain blank.

## Round 3 — editable Word document

User prompt (exact):

Great! Please help me with preparing the document file (I will do the ZIP of the directory myself after once you are done). Provide a Word document (so that I can edit). Make sure to follow very simple format, cinluding tables (I am not worried about aesthetics, I am more concerned with relevance and that the information provided is legit).

Visible progress replies (exact):
1. I’ll prepare an editable Word document with simple tables, verified links, and descriptions consistent with your submitted report. I’ll keep the repository unchanged and leave the ZIP to you.
2. The report provides most of the descriptions and links we need. I’m measuring the upstream source-code sizes to fill the missing line-count requirement, and I’ll distinguish the retrieval and VLM environments so the version table is accurate.
3. The draft now includes the three required link categories, runnable entry points, datasets and models, measurement tools, and measured source-code sizes. I’m checking the links and Word layout before handing it over.

Assistant work and outcome (labeled summary): Created Group11.Code.docx with editable native Word tables and hyperlinks. It identifies main at e16de0e988976da3bbbf4bfcd0025d7008674392, provides direct links for source, executable programs and README, catalogs core external software with measured code sizes, lists models/data and access conditions, and documents measurement tools and hosting. It preserves the distinction between frozen-router and exploratory-cascade runs and separate retrieval/VLM/CPU-analysis environments. No new experiments or installed-environment validation is claimed. Pascal remains responsible for assembling the corresponding ZIP.

Reads and verification:
- Reconfirmed main head with GitHub connector and fetched full recursive tree; head unchanged from first assessment.
- Reused earlier inspected root instructions, README, source code, logs and guides at that same immutable commit.
- Re-read data/README.md, scripts/pace/task5/README.md, and the VLM wrapper; delegated targeted inspection of Task 2/3/4/5/cascade/Task 6 guides and measurement scripts.
- Re-read submitted final report slides 4–6 locally; used earlier reading of slides 26 and 28–30.
- Obtained official upstream source archives because the GitHub connector cannot download binary archives; all downloads were for read-only inventory calculations in scratch.
- Resolved upstream versions to full commits and counted source archives using cloc 2.06. Root summed language-level code counts after a consistent explicit exclusion list. Blank/comment lines excluded, tests/examples/bundled source included, absent submodules not counted. These are package-size measurements, not execution results or team-authorship measures.
- Verified all internal code/document targets against the exact GeoCache source snapshot. Checked 23 unique external/home links by HTTP HEAD: all returned success. Final Word relationships contain 71 hyperlink insertions and 59 unique hyperlink relationships.
- Built with bundled python-docx. An initial local authoring attempt referenced the nonexistent style 'Table Normal'; corrected to 'Normal Table' and rebuilt successfully. No user repository was involved.
- Rendered the DOCX to images, reviewed each page, and adjusted pagination to remove an orphan final paragraph and balance the software inventory. A delegated factual review found no material issue. Final page inspection and persisted file status are confirmed in the delivered response.

Limitations: Did not run any GeoCache tests, PACE jobs, model inference, benchmarks, or clean environment installation. Third-party source sizes follow cloc classifications; duplicate-file handling follows defaults. Executable guides describe prerequisites; a standalone all-inputs ZIP is not claimed. Model revision abbreviations reproduced from the submitted report are labeled as recorded identifiers. The document was not submitted to the course.

Code-contributions record: No project code incorporated or modified. Only a separate document and this AI-use record were authored. Local document-building and validation scripts are temporary authoring tools, not contributions to GeoCache. No commit, push, or merge.

Revisions record: New Word submission guide; source/code/README/results retained unchanged. Clarified separate environment versions and catalogued actual runnable entry points. The earlier planning exchange is recorded here retrospectively with exact user prompts and labeled response summary.

Draft helpfulness 4/5: useful editable submission inventory with verified pointers and independently measured upstream sizes; no runtime reproducibility test and final submission remains Pascal's responsibility. Pascal's own-word strategy, critique, and learning rating remain blank.

### Source-size evidence (measured, not estimated)

The following compact ledger retains exact counted source identities and totals. The Word document contains clickable source links and the counting method.

```json
{
  "tool": "cloc 2.06",
  "excluded_language_groups": [
    "CSS",
    "CSV",
    "Glade",
    "HTML",
    "INI",
    "JSON",
    "Jupyter Notebook",
    "Markdown",
    "Properties",
    "SVG",
    "TOML",
    "TeX",
    "Text",
    "Unity-Prefab",
    "XML",
    "YAML",
    "diff",
    "reStructuredText"
  ],
  "packages": [
    {
      "repo": "pytorch/pytorch",
      "version": "v2.1.1",
      "sha": "4c55dc50355d5e923642c59ad2a23d6ad54711e7",
      "code_lines": 2398684,
      "archive_sha256": "9b73a7d3e1a2186d80de20b12eec319e740d9ec9ee59e7e1b6b04f34fa961226"
    },
    {
      "repo": "vllm-project/vllm",
      "version": "v0.11.2",
      "sha": "275de34170654274616082721348b7edd9741d32",
      "code_lines": 526078,
      "archive_sha256": "8dcfe01cc7280a2f4072668f2734b2245d834c246390f0f4d259c6b26b71ca0c"
    },
    {
      "repo": "huggingface/transformers",
      "version": "v4.42.0",
      "sha": "6c1d0b069de22d7ed8aa83f733c25045eea0585d",
      "code_lines": 921147,
      "archive_sha256": "ce36ec4992e819b108fd37147798fa8bb3be903a53e922a778c2c365c9817593"
    },
    {
      "repo": "pytorch/pytorch",
      "version": "v2.9.0",
      "sha": "0fabc3ba44823f257e70ce397d989c8de5e362c1",
      "code_lines": 2608471,
      "archive_sha256": "3f0096b003937f8a29daea24496a7eef5b058d780e62dfd665df38bd88691b70"
    },
    {
      "repo": "huggingface/transformers",
      "version": "v4.57.3",
      "sha": "47b0e478f324b54f177ea7998a0791870fdd0324",
      "code_lines": 1050547,
      "archive_sha256": "f6f4d8c73fa29d29504b0c8013081668b29860d93ff95988d82ed8398fa532fe"
    },
    {
      "repo": "facebookresearch/faiss",
      "version": "v1.13.0",
      "sha": "3c54e2efb891b1a317e69308097ba54122c3b033",
      "code_lines": 144992,
      "archive_sha256": "503b57b5584122c2efb19177efda5f2b424d20b7d38a79f4b8ad5be8bfa9daae"
    },
    {
      "repo": "numpy/numpy",
      "version": "v1.26.4",
      "sha": "9815c16f449e12915ef35a8255329ba26dacd5c0",
      "code_lines": 389766,
      "archive_sha256": "21f4cfe7d5b230f0e6beeada1933188534778a632ea60c3e780e51aaaaab2b58"
    },
    {
      "repo": "pandas-dev/pandas",
      "version": "v2.3.3",
      "sha": "9c8bc3e55188c8aff37207a74f1dd144980b8874",
      "code_lines": 440214,
      "archive_sha256": "397190a3bf95189403cae3cd7463d24e2eb667eccb0655c8ad05c11d26388ac7"
    },
    {
      "repo": "scipy/scipy",
      "version": "v1.17.0",
      "sha": "8c75ae75176236f233824e9a0483c26a69e6dfec",
      "code_lines": 495532,
      "archive_sha256": "db01e54f1ae54f5e887fe65938e35d73b3c91564e474d3a35dee135f4f69acbe"
    },
    {
      "repo": "matplotlib/matplotlib",
      "version": "v3.10.8",
      "sha": "1392cbe3c79cdb93f9282747841d648770f60249",
      "code_lines": 220615,
      "archive_sha256": "5e536c665f3627d0351d882e2a203fc0d09ce028dba3201153b70e94eeb6490a"
    },
    {
      "repo": "python-pillow/Pillow",
      "version": "11.3.0",
      "sha": "89f1f4626a2aaf5f3d5ca6437f41def2998fbe09",
      "code_lines": 87898,
      "archive_sha256": "3d3a5b1c89d2c7ced84099921af02bc9e619fc9f20469ce2dd854b872ba2302d"
    },
    {
      "repo": "pandas-dev/pandas",
      "version": "v2.2.3",
      "sha": "0691c5cf90477d3503834d983f69350f250a6ff7",
      "code_lines": 436715,
      "archive_sha256": "2358f68a22c8932306bb7f358316173406fbb55c6d897cfe2a1251e8c1dae733"
    },
    {
      "repo": "numpy/numpy",
      "version": "v2.3.5",
      "sha": "c3d60fc8393f3ca3306b8ce8b6453d43737e3d90",
      "code_lines": 421353,
      "archive_sha256": "49e3441dce6a47cb1c752cae7e23eed2f5900f23bd28a1bf514f7e336f87b242"
    },
    {
      "repo": "SchedMD/slurm",
      "version": "26.05.4",
      "sha": "85014568d41355489419c92bd41b3d8c63849020",
      "code_lines": 642883,
      "archive_sha256": "be335f5cc39334deb650d5ff60203558ad5f5d1e68393b0edcac14bb49c944a4"
    },
    {
      "repo": "Applied-Machine-Learning-Lab/G3",
      "version": "b4e3acf",
      "sha": "b4e3acf7c0ac51221f21b7877fefb4826715c9e2",
      "code_lines": 1058
    },
    {
      "repo": "pascalbermeo/GeoCache",
      "version": "e16de0e",
      "sha": "e16de0e988976da3bbbf4bfcd0025d7008674392",
      "code_lines": 28623
    }
  ]
}
```


### Completion record

All six rendered pages of the final Word document were visually inspected. The editable Word document was saved successfully. No repository files were modified. The separate AI-use record was updated outside the repository.

Exact final reply:

Prepared the editable Word document with simple tables, verified links, and measured source-code sizes. The repository remains unchanged.

Group11.Code.docx [REDACTED_PRIVATE_ARTIFACT_LINK]

Separate AI-use record [REDACTED_PRIVATE_ARTIFACT_LINK]

## December 11, 2026 — Printed package replies

**PB-2026-12-11-CODE-PACKAGE-ASSESSMENT · PDF verification**
[Transcript checklist](transcript-review-2026-12-11.md) · [Interactions](../pascal-bermeo.md) · [Code contributions](code-contributions.md) · [Revisions](revisions.md)

The seven-page *Final Project Code Package* export contains three user prompts and three replies. All three prompts were already preserved above. Round 1 on pages 1–4 supports the prepared response. Round 3 on pages 6–7 confirms the short response and artifact labels, with private link destinations withheld. The previously summarized round 2 starts on page 4. Its answer on pages 5–6 follows with the visible wording, table spacing and line breaks normalized. The review is historical. It did not change the package, the repository version quoted in the Word document or the division of work.


````text
Yes—the submitted presentation is useful, and Professor Liu’s clarification lets us keep this focused on
documenting and preserving the completed work. Your plan to submit a Word document with links plus
a ZIP of the current repository files fits that purpose.

The presentation already supplies much of the information we need:

Slides                 Material we can reuse

4                      Open-source components, their roles, versions, and URLs

5                      Dataset descriptions, sizes, and uses

6                      Which components are your team’s code and how they connect to reused software

26                     The existing README’s contents

28–30                  Optional supporting references for the code walkthrough

We can use these descriptions to keep the submission consistent with your final report. There is no need to
rewrite the presentation or the repository README.

Regarding cloning and ZIP files: I gave that point more weight than this bookkeeping submission needs.

A ZIP contains the current files. A Git clone contains the files plus Git metadata and history. Some
existing runners inspect that metadata when someone executes them, which is why I mentioned cloning.

That does not mean there is something wrong with your code, commit history, or ZIP. For preserving the
submitted code, a normal repository ZIP is appropriate. The GitHub repository remains available separately
for anyone who needs the Git-based execution workflow. We do not need to modify the runners or
include Git history in your ZIP for the plan we are discussing.

I suggest proceeding as follows:

     1. Identify the repository snapshot being submitted.
          Record its commit identifier so the Word document and ZIP refer to the same version. This is simply
          a reference for the submitted work.

      2. Prepare the Word document around the three main requirements.
          Include clearly labeled links to:

                 Source code: the implementation, analysis, and scripts directories.
                 Executable code: specific runnable Python programs and job scripts, alongside their existing
                 execution guides.
                 README: the existing root README.

      3. Add concise supplementary tables using the presentation.
          Reuse slides 4–6 for open-source components, datasets, and measurement tools. To cover the
          conditional second set of instructions, fill in missing programming-language and line-count
          information for the relevant software packages. Model checkpoints, indexes, and datasets do not
          have meaningful source-code line counts.

      4. Perform a bookkeeping check.
          Confirm that links work, referenced files exist, descriptions match the submitted work, and the Word
          document corresponds to the ZIP. This does not call for new GPU experiments or benchmark reruns.

      5. You assemble and upload the two files.
          Use the requested group-based ZIP naming, such as Group11.Code.zip, and keep the linked
          repository accessible for the required two years.

The expected work is preparing the submission document and checking its references. The existing
repository can remain unchanged. Nothing was edited or created during this assessment.
````

The original draft assessment remains 4/5. The response distinguished preservation from execution and identified the relevant slide references. It proposed checks and could not establish the contents of a ZIP that Pascal had yet to prepare.

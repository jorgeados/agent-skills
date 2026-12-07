# Step 6 — State of the art

_Read when 6 runs, runs again, or is imported._

**Goal.** `sota.md`: for each capability the pick needs, what today's technology and research can do, with dated sources, so the technology selection in step 7d starts from a current field.

**Runner and fallback.** Technical-pack and academic-pack researchers (fresh subagents) and a fresh verifier. Every paper tool has a fallback in the table below. deep-research and notebooklm are optional.

## Procedure

1. **Capability questions.** Write 3 to 6, each a testable sentence, such as "read the line items of a receipt photo in under 2 s on a mid-range phone".
2. **Researchers.** Spawn one technical-pack researcher for each 1 or 2 questions, with the brief skeleton from `references/research-packs.md`; each writes `raw/sota-<n>.md`. Add an academic-pack researcher when a question depends on a research-grade technique. In full mode the academic pack runs unless `sota.md` says `N/A: <reason>`.
3. **The paper chain**, with the tool names live on this host:

   | Move | Tool | Fallback |
   |---|---|---|
   | Discover | alphaXiv `discover_papers` (2 searches per message); Hugging Face `hf_fs` with `search hf://papers <query>` | WebSearch on arxiv.org |
   | Read | alphaXiv `answer_pdf_queries` or `get_paper_content`; Hugging Face `hf_fs` with `cat hf://papers/<id>/paper.md` | WebFetch of the arXiv HTML page |
   | Code | alphaXiv `read_files_from_github_repository`; `gh`; DeepWiki | `gh api` reads |
   | Supersession | OpenAlex `list_citations`: newer work that cites and replaces the paper | WebSearch for citing work |
   | Resolve | OpenAlex `resolve_references`: every citation is real | open each DOI or arXiv page |

   At `research=deep`, chase citations two levels deep in both directions.
4. **NotebookLM.** At `research=deep`, offer once a NotebookLM comparison grid over the 5 to 10 key PDFs, through the notebooklm skill. It adds 15 to 30 min.
5. **Write `sota.md`** from `references/templates/sota.md`:
   - per capability, the options: the leader, a challenger, and one wildcard;
   - the candidate finalists per layer, for step 7d;
   - feasibility contradictions. Tell the user about each one at once, because it may lead to a PIVOT;
   - the `## Citation check:` line.
6. **Verify.** A fresh subagent checks `sota.md`: every date, every preprint and peer-review label, that each number comes from its original paper with its setting, and that every citation resolves. It writes `raw/sota-verifier.md` with the line `Critical issues: <n>`. Fix them, or show them to the user.

## Done when

`state.py check <run> --exit 6` passes (`state.py explain 6`).

## Checkpoint

None, unless a feasibility contradiction appears.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 6 --status passed --by claude \
  --note "<n> capability questions; academic pack <ran|N/A>" [--set degraded=<tool>:<fallback>,...]
```

**Cost:** full 20 to 60 min; lite 5 to 20 min.

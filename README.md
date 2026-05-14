# chemverify

**Deterministic verification engine for chemistry notebook workflows.**

Dimensional analysis, concentration lineage tracking, stale-output detection, and reproducibility scoring — built for analytical chemists, pharmaceutical scientists, and computational QA workflows.

---

## What this is

`chemverify` is scientific infrastructure for verifying chemistry computations in Jupyter notebooks. It detects:

- **Dimensional inconsistencies** — unit mismatches, impossible conversions, concentration/volume confusion
- **Broken dilution chains** — C1V1 ≠ C2V2 violations across multi-step preparations
- **Stale outputs** — cells executed out of order, outputs that don't reflect current code
- **Hidden state** — variables from deleted cells, non-visible dependencies
- **Reproducibility risks** — unexecuted cells, execution gaps, environment drift

The core engine is **deterministic** — no LLMs, no probabilistic guessing. Verification is symbolic and auditable.

## What this is NOT

- Not an AI chemist or copilot
- Not a medical/drug discovery assistant
- Not a chatbot or RAG application
- Not a code generator

This is **computational QA infrastructure** for scientific workflows.

## Installation

```bash
uv add chemverify
# or
pip install chemverify
```

## Quick start

```bash
# Full verification check
chemverify check notebook.ipynb

# Stale output detection
chemverify staleness notebook.ipynb

# Variable dependency lineage
chemverify lineage notebook.ipynb

# JSON report for CI integration
chemverify report notebook.ipynb --format json
```

## Example output

```
╭─────────────── chemverify ───────────────╮
│ stale_notebook.ipynb                      │
╰──────────────────────────────────────────╯
  Cells: 5 (python)
  Kernel: python3

┌─────────────── Staleness Warnings ───────────────┐
│ Cell │ Severity │ Issue                           │
│ 1    │ error    │ Out-of-order execution          │
│ 3    │ warning  │ Unexecuted cell                 │
└──────────────────────────────────────────────────┘

┌─────────── Reproducibility Score ─────────────┐
│ Component            │ Score │ Details         │
│ execution_linearity  │ 0.50  │ 1 out-of-order │
│ staleness            │ 0.75  │ 1 error        │
│ hidden_state         │ 0.80  │ 2 hidden vars  │
│ cell_completeness    │ 0.75  │ 3/4 executed   │
└───────────────────────────────────────────────┘

  Overall: 0.68 (Grade: C, Risk: medium)
```

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    CLI / Reports                          │
├─────────────────────────────────────────────────────────┤
│              Reproducibility Scoring                      │
├──────────────┬──────────────┬───────────────────────────┤
│  Dimensional │ Concentration│    Notebook Semantic       │
│  Analysis    │ Lineage      │    Analysis                │
│  Engine      │ Engine       │                            │
├──────────────┴──────────────┴───────────────────────────┤
│              Provenance Event Layer                       │
├─────────────────────────────────────────────────────────┤
│              Notebook Parser (nbformat)                   │
└─────────────────────────────────────────────────────────┘
```

**Design principles:**
1. Deterministic verification engine at the core
2. Provenance/event tracking as the connective layer
3. AI explanation as an optional consumer of deterministic evidence (future)

## Core modules

| Module | Purpose |
|--------|---------|
| `chemverify.core.dimensions` | Symbolic dimensional analysis, unit propagation, C1V1=C2V2 validation |
| `chemverify.core.concentration` | Dilution chain modeling, lineage graphs, solution tracking |
| `chemverify.notebook.parser` | Notebook parsing, AST analysis, variable dependency extraction |
| `chemverify.notebook.staleness` | Stale output detection, hidden state analysis, execution ordering |
| `chemverify.provenance.events` | Provenance event schema, concentration events, environment snapshots |
| `chemverify.scoring.reproducibility` | Composite reproducibility scoring, risk grading |
| `chemverify.cli.main` | CLI interface with rich terminal output |

## Who this is for

- **Analytical chemists** preparing solutions and dilution series in notebooks
- **Pharmaceutical scientists** documenting assay preparation workflows
- **QA engineers** auditing computational notebooks for correctness
- **Lab managers** reviewing notebook submissions for reproducibility
- **CI pipelines** gating notebook PRs on verification checks

## Development

```bash
git clone https://github.com/rodrigosf672/chemverify.git
cd chemverify
uv sync --all-extras
uv run pytest
uv run ruff check src/ tests/
uv run mypy src/
```

## License

MIT

# chemverify — Technical Design Document

## 1. Product Framing

### What this project actually is

`chemverify` is a deterministic verification engine for chemistry computations performed in Jupyter notebooks. It performs dimensional analysis, concentration lineage tracking, stale-output detection, and reproducibility scoring — providing computational QA infrastructure for scientific workflows.

### Who it is for

- **Analytical chemists** who prepare solutions, dilution series, and standard curves in notebooks
- **Pharmaceutical scientists** documenting assay preparations, stability studies, and method validations
- **QA engineers** auditing computational notebooks for scientific correctness
- **Lab directors** reviewing notebook submissions before regulatory filing
- **CI/CD pipelines** that gate notebook PRs on verification checks

### Why it matters

Chemistry notebooks accumulate silent failures:
- A variable defined in a deleted cell still exists in kernel memory — the notebook "works" but is irreproducible
- A concentration is redefined in cell 15 but the dilution in cell 8 still shows the old output
- Units are carried as comments (`# mol/L`) rather than enforced programmatically
- C1V1=C2V2 is computed with mismatched units (mM vs µM) and nobody catches it
- A serial dilution series has one step wrong but the error propagates silently

These are not edge cases. They are the **default failure mode** of notebook-based chemistry workflows.

### Why current notebook workflows fail

1. **Notebooks are stateful** — execution order ≠ cell order. Re-running cell 3 doesn't re-run cells 4-10.
2. **Outputs persist independently of code** — you can change code without updating outputs.
3. **Variables leak across cells** — no isolation, no explicit dependencies.
4. **Unit tracking is manual** — comments rot, Pint/quantities are optional.
5. **Reproducibility requires discipline** — "Restart & Run All" is advice, not enforcement.

### Why existing AI tooling misses this problem

AI tooling focuses on **generation** — writing code, suggesting completions, answering questions. The failure mode in chemistry notebooks is not "I couldn't write the code" but "the code appears correct but has a dimensional inconsistency, stale output, or hidden dependency that makes the result untrustworthy."

No LLM can reliably verify C1V1=C2V2 consistency across a 40-cell notebook. This requires **symbolic, deterministic verification** — which is exactly what `chemverify` provides.

---

## 2. Scientific Workflow Analysis

### Concentration workflows

A typical analytical chemistry workflow:
1. Weigh solid → mass (mg)
2. Dissolve in volume → mass concentration (mg/mL)
3. Convert via molecular weight → molar concentration (mol/L)
4. Apply purity correction → adjusted concentration
5. Dilute stock → working concentration
6. Serial dilute → calibration standards

Each step has dimensional constraints. A broken constraint at step 3 silently propagates through steps 4-6.

### Dilution chains

The dilution equation C₁V₁ = C₂V₂ is trivial in isolation but becomes fragile at scale:
- 7-point serial dilution = 6 sequential C₁V₁ = C₂V₂ calculations
- Each step's output is the next step's input
- One wrong volume propagates through the entire series
- Mixed units (mL in one step, µL in the next) compound silently

### Pharmaceutical workflows

Pharmaceutical method validation requires:
- System suitability standards at precise concentrations
- Bracketing and trending of calibration
- Stability-indicating preparations with time-point dilutions
- Forced degradation with concentration tracking

All documented in notebooks. All fragile.

### Provenance challenges

In regulated environments (GxP):
- Which notebook version produced this result?
- Was the calculation reproducible at the time of filing?
- Which packages were installed?
- Were cells executed in order?
- Is there any hidden state?

Current notebooks provide almost none of this provenance.

---

## 3. MVP Definition

### Smallest useful scope

The MVP delivers four verifiable capabilities:

1. **Dimensional analysis** — detect unit mismatches and validate C₁V₁=C₂V₂
2. **Staleness detection** — identify out-of-order execution and stale outputs
3. **Hidden state detection** — find variables from deleted/invisible cells
4. **Reproducibility scoring** — composite risk grade for notebooks

### Realistic implementation boundaries

- Static analysis only (no kernel execution)
- Python notebooks only
- AST-based variable extraction (not runtime tracing)
- Pattern-based unit extraction (not full symbolic execution)
- Single-notebook scope (not cross-notebook lineage)

### What should NOT be included initially

- ❌ Real-time kernel instrumentation
- ❌ JupyterLab extension
- ❌ Multi-notebook dependency graphs
- ❌ Database-backed provenance storage
- ❌ LLM explanation layer
- ❌ Web dashboard
- ❌ R notebook support
- ❌ Spreadsheet verification
- ❌ Full symbolic execution

---

## 4. Repository Structure

```
chemverify/
├── src/
│   └── chemverify/
│       ├── __init__.py
│       ├── core/
│       │   ├── __init__.py
│       │   ├── dimensions.py          # Unit registry, dimensional checks, C1V1=C2V2
│       │   └── concentration.py       # Solution model, dilution chains, lineage graph
│       ├── notebook/
│       │   ├── __init__.py
│       │   ├── parser.py              # nbformat parsing, AST analysis, dependency graph
│       │   └── staleness.py           # Stale output detection, hidden state analysis
│       ├── provenance/
│       │   ├── __init__.py
│       │   └── events.py              # Event schema, provenance log, serialization
│       ├── scoring/
│       │   ├── __init__.py
│       │   └── reproducibility.py     # Composite scoring, risk grading
│       └── cli/
│           ├── __init__.py
│           └── main.py                # Click CLI with Rich output
├── tests/
│   ├── unit/
│   │   ├── test_dimensions.py
│   │   ├── test_concentration.py
│   │   ├── test_notebook_parser.py
│   │   ├── test_staleness.py
│   │   └── test_scoring.py
│   ├── fixtures/
│   │   ├── simple_dilution.ipynb
│   │   └── stale_notebook.ipynb
│   └── integration/
├── docs/
│   └── DESIGN.md
├── .github/
│   └── workflows/
│       └── ci.yml
├── pyproject.toml
├── README.md
├── LICENSE
└── .gitignore
```

### Module boundaries

| Module | Responsibility | Dependencies |
|--------|---------------|--------------|
| `core.dimensions` | Unit math, dimensional checking | `pint` |
| `core.concentration` | Solution modeling, dilution graphs | `core.dimensions`, `networkx` |
| `notebook.parser` | Notebook structure, AST analysis | `nbformat` |
| `notebook.staleness` | Execution anomalies, hidden state | `notebook.parser` |
| `provenance.events` | Event schemas, serialization | None (stdlib only) |
| `scoring.reproducibility` | Composite scoring | `notebook.parser`, `notebook.staleness` |
| `cli.main` | User interface | All modules, `click`, `rich` |

---

## 5. Architecture Design

### System architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         CLI Layer                                 │
│  chemverify check | staleness | lineage | report | dimensions    │
├─────────────────────────────────────────────────────────────────┤
│                    Scoring Engine                                 │
│  execution_linearity | staleness | hidden_state | completeness   │
├───────────────────┬─────────────────┬───────────────────────────┤
│  Dimensional      │  Concentration  │  Notebook Semantic         │
│  Analysis         │  Lineage        │  Analysis                  │
│                   │                 │                            │
│  • Unit registry  │  • Solution     │  • AST parsing            │
│  • Propagation    │    model        │  • Dependency graph        │
│  • C1V1=C2V2     │  • Dilution     │  • Execution ordering      │
│  • Compatibility  │    chain        │  • Staleness detection     │
│                   │  • Lineage      │  • Hidden state            │
│                   │    graph        │                            │
├───────────────────┴─────────────────┴───────────────────────────┤
│                  Provenance Event Layer                           │
│  concentration_events | dilution_events | environment_snapshots   │
├─────────────────────────────────────────────────────────────────┤
│                  Notebook Parser (nbformat)                       │
│  cell extraction | metadata | execution_count | outputs          │
└─────────────────────────────────────────────────────────────────┘
```

### Data flow: notebook verification

```
notebook.ipynb
      │
      ▼
┌─────────────┐
│ Parse       │ → NotebookStructure (cells, metadata, kernel)
└─────┬───────┘
      │
      ├──────────────────────┐
      ▼                      ▼
┌─────────────┐    ┌────────────────┐
│ Staleness   │    │ AST Analysis   │
│ Detection   │    │ Dependencies   │
└─────┬───────┘    └───────┬────────┘
      │                    │
      ▼                    ▼
┌─────────────┐    ┌────────────────┐
│ Hidden      │    │ Dimensional    │
│ State       │    │ Extraction     │
└─────┬───────┘    └───────┬────────┘
      │                    │
      └────────┬───────────┘
               ▼
      ┌────────────────┐
      │ Scoring Engine │ → ReproducibilityScore
      └────────┬───────┘
               ▼
      ┌────────────────┐
      │ Report / CLI   │ → Terminal output, JSON export
      └────────────────┘
```

### Concentration lineage flow

```
Cell 1: stock_conc = 1.0  # M
Cell 2: stock_vol = 100   # mL
Cell 3: target = stock_conc * stock_vol / final_vol
Cell 5: diluted = target / 10

         ┌─────────────┐
         │ stock_conc  │ ── defines ──→ Quantity(1.0, "M")
         │ Cell 1      │
         └──────┬──────┘
                │
                ▼ (used by)
         ┌─────────────┐
         │ target      │ ── defines ──→ Quantity(?, derived)
         │ Cell 3      │
         └──────┬──────┘
                │
                ▼ (used by)
         ┌─────────────┐
         │ diluted     │ ── defines ──→ Quantity(?, derived)
         │ Cell 5      │
         └─────────────┘
```

### Environment tracking flow

```
notebook.ipynb
      │
      ▼
┌──────────────────┐
│ Kernel metadata  │ → kernel_name, language_version
├──────────────────┤
│ Package versions │ → {numpy: "1.26", pint: "0.23", ...}
├──────────────────┤
│ Platform info    │ → OS, architecture, Python build
├──────────────────┤
│ Timestamp        │ → ISO-8601 verification time
└──────────────────┘
      │
      ▼
  EnvironmentSnapshot (stored in provenance log)
```

---

## 6. Dimensional Analysis Engine Design

### Design principles

1. **Pint as foundation** — leverage the standard Python unit library
2. **Chemistry-specific extensions** — molarity, mass concentration, common lab units
3. **Symbolic tracking** — track what dimension a variable *should* be, not just what it *is*
4. **Consistency checking** — verify that operations produce dimensionally valid results
5. **Dilution validation** — C₁V₁=C₂V₂ as a first-class operation

### Unit registry extensions

```python
# Standard Pint + chemistry-specific units
_ureg.define("molar = mol / liter = M")
_ureg.define("millimolar = millimol / liter = mM")
_ureg.define("micromolar = micromol / liter = uM = µM")
_ureg.define("nanomolar = nanomol / liter = nM")
```

### Dimension classification

```python
class DimensionClass(Enum):
    MASS = "mass"                         # g, mg, µg, kg
    VOLUME = "volume"                     # L, mL, µL
    AMOUNT = "amount"                     # mol, mmol, µmol
    CONCENTRATION = "concentration"       # mol/L, mM, µM
    MASS_CONCENTRATION = "mass_concentration"  # mg/mL, g/L
    DIMENSIONLESS = "dimensionless"       # ratios, purity
    TIME = "time"                         # s, min, hr
    TEMPERATURE = "temperature"           # °C, K
    UNKNOWN = "unknown"
```

### Dilution validation algorithm

```
validate_dilution(c1, v1, c2, v2):
  1. Check c1 dimensionally compatible with c2 (both concentrations)
  2. Check v1 dimensionally compatible with v2 (both volumes)
  3. Compute product_lhs = c1 * v1 (in common units)
  4. Compute product_rhs = c2 * v2 (in common units)
  5. Compute relative_error = |lhs - rhs| / max(|rhs|, ε)
  6. If relative_error > tolerance → VIOLATION
  7. Otherwise → CONSISTENT
```

### Example transformation objects

```json
{
  "transformation": "dilution",
  "source": {
    "concentration": {"magnitude": 1.0, "unit": "molar"},
    "volume": {"magnitude": 1.0, "unit": "mL"}
  },
  "result": {
    "concentration": {"magnitude": 0.1, "unit": "molar"},
    "volume": {"magnitude": 10.0, "unit": "mL"}
  },
  "validation": {
    "c1v1": {"magnitude": 0.001, "unit": "mol"},
    "c2v2": {"magnitude": 0.001, "unit": "mol"},
    "consistent": true,
    "relative_error": 0.0
  }
}
```

---

## 7. Chemistry-Aware Provenance Model

### Provenance event schema

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440001",
  "event_type": "concentration_defined",
  "timestamp": "2026-05-14T10:30:00Z",
  "notebook_path": "experiment_042.ipynb",
  "cell_index": 3,
  "line_number": 2,
  "data": {
    "variable_name": "stock_concentration",
    "magnitude": 1.0,
    "unit": "molar",
    "solute": "NaCl"
  },
  "parent_event_id": null
}
```

### Concentration lineage schema

```json
{
  "lineage": [
    {
      "id": "uuid-1",
      "event_type": "concentration_defined",
      "variable": "stock",
      "magnitude": 1.0,
      "unit": "molar",
      "cell_index": 1
    },
    {
      "id": "uuid-2",
      "event_type": "dilution_performed",
      "source_variable": "stock",
      "result_variable": "working_solution",
      "source_concentration": "1.0 molar",
      "source_volume": "1.0 mL",
      "result_concentration": "0.1 molar",
      "result_volume": "10.0 mL",
      "consistent": true,
      "cell_index": 4
    }
  ]
}
```

### Dilution event schema

```json
{
  "id": "uuid-dilution-1",
  "source_concentration": 1.0,
  "source_concentration_unit": "molar",
  "source_volume": 1.0,
  "source_volume_unit": "mL",
  "result_concentration": 0.1,
  "result_concentration_unit": "molar",
  "result_volume": 10.0,
  "result_volume_unit": "mL",
  "is_consistent": true,
  "cell_index": 5,
  "timestamp": "2026-05-14T10:32:00Z"
}
```

### Environment snapshot schema

```json
{
  "id": "uuid-env-1",
  "timestamp": "2026-05-14T10:30:00Z",
  "python_version": "3.12.4",
  "kernel_name": "python3",
  "packages": {
    "numpy": "1.26.4",
    "pint": "0.23",
    "pandas": "2.2.0",
    "scipy": "1.12.0"
  },
  "platform": "darwin-arm64",
  "notebook_path": "experiment_042.ipynb"
}
```

---

## 8. Notebook Semantic Analysis

### execution_count semantics

`execution_count` in Jupyter is a **monotonically increasing global counter** per kernel session:
- `None` means never executed in current session
- Non-monotonic ordering across cells → out-of-order execution
- Gaps → cells were deleted or re-executed

This provides strong signals about execution history without needing kernel instrumentation.

### Stale output detection strategy

A cell output is potentially stale when:
1. The cell's `execution_count` is lower than a preceding cell's
2. A variable it depends on was redefined in a later-executed cell
3. The cell has output but `execution_count` is None
4. There's a gap in execution counts suggesting deleted re-executions

### AST analysis approach

For each code cell:
1. Parse source with `ast.parse()`
2. Walk the AST for `ast.Assign`, `ast.AnnAssign` → **defines**
3. Walk for `ast.Name(ctx=Load)` → **uses**
4. Build cross-cell dependency edges: cell B **depends on** cell A if B uses a variable A defines

### Variable dependency graphs

```
Cell 0: [defines: x]
Cell 1: [defines: y, uses: x]           → depends on Cell 0
Cell 2: [defines: z, uses: x, y]        → depends on Cell 0, Cell 1
Cell 3: [defines: result, uses: z]      → depends on Cell 2
```

If Cell 0 has `execution_count=5` but Cell 1 has `execution_count=2`, Cell 1's output is stale.

### Hidden state detection

Hidden state occurs when a cell **uses** a variable that no visible cell **defines**. Sources:
- Deleted cells (variable still in kernel memory)
- `%run` magic commands
- `exec()`/`eval()` calls
- Interactive widget state
- Imports from non-standard locations

### Unit extraction from notebook code (future)

Pattern-based extraction for the MVP:
```python
# Pattern: comment annotation
concentration = 0.1  # mol/L  →  Quantity(0.1, "mol/L")

# Pattern: Pint usage
concentration = 0.1 * ureg.molar  →  Quantity(0.1, "molar")

# Pattern: variable naming conventions
stock_mM = 100  →  infer millimolar
volume_uL = 50  →  infer microliter
```

---

## 9. CLI Design

### Subcommands

```bash
chemverify check <notebook>              # Full verification suite
chemverify staleness <notebook>          # Stale output analysis only
chemverify lineage <notebook>            # Variable dependency graph
chemverify dimensions <notebook>         # Dimensional analysis (future)
chemverify report <notebook> [--format]  # Structured report
chemverify score <notebook>              # Reproducibility score only
```

### Output formats

- **Terminal** (default): Rich tables with color-coded severity
- **JSON** (`--format json`): Machine-readable for CI integration
- **SARIF** (future): Standard static analysis format for GitHub integration

### JSON export structure

```json
{
  "notebook": "experiment.ipynb",
  "timestamp": "2026-05-14T10:30:00Z",
  "cell_count": 15,
  "kernel": "python3",
  "score": {
    "overall": 0.72,
    "grade": "C",
    "risk_level": "medium",
    "components": [...]
  },
  "staleness": {
    "linear_execution": false,
    "warnings": [...]
  },
  "hidden_state": [...],
  "dimensions": {
    "violations": [...],
    "checked_count": 12
  }
}
```

### Exit codes for CI

| Code | Meaning |
|------|---------|
| 0 | All checks pass, score ≥ threshold |
| 1 | Verification failures detected |
| 2 | Critical issues (dimensional violations, hidden state) |
| 3 | Notebook could not be parsed |

---

## 10. Jupyter Integration

### Lightweight extension strategy

Phase 1 (MVP): **No extension needed** — CLI operates on saved `.ipynb` files.

Phase 2: **Pre-save hook** — verify notebook before save:
```python
# jupyter_server_config.py
c.FileContentsManager.pre_save_hook = chemverify_pre_save
```

Phase 3: **JupyterLab extension** — inline warnings in notebook UI.

### Notebook metadata injection

After verification, inject results into notebook metadata:
```json
{
  "metadata": {
    "chemverify": {
      "last_verified": "2026-05-14T10:30:00Z",
      "score": 0.85,
      "grade": "B",
      "version": "0.1.0"
    }
  }
}
```

### Cell-level provenance (future)

Inject per-cell verification metadata:
```json
{
  "metadata": {
    "chemverify": {
      "defines": ["stock_concentration"],
      "units": {"stock_concentration": "molar"},
      "depends_on_cells": [0, 1]
    }
  }
}
```

---

## 11. Reproducibility Scoring

### Scoring components

| Component | Weight | Measures |
|-----------|--------|----------|
| `execution_linearity` | 2.0 | Were cells executed in order? |
| `staleness` | 1.5 | Are outputs current? |
| `hidden_state` | 1.5 | Are all dependencies visible? |
| `cell_completeness` | 1.0 | Were all cells executed? |
| `dimensional_consistency` | 2.0 | (future) Are units correct? |
| `provenance_completeness` | 1.0 | (future) Is lineage tracked? |

### Grading scale

| Grade | Score range | Risk level |
|-------|-------------|-----------|
| A | ≥ 0.90 | Low |
| B | 0.80 – 0.89 | Low |
| C | 0.70 – 0.79 | Medium |
| D | 0.50 – 0.69 | High |
| F | < 0.50 | Critical |

### Scoring philosophy

- **Penalize non-linearity heavily** — out-of-order execution is the #1 reproducibility risk
- **Hidden state is severe** — variables from nowhere indicate structural problems
- **Gaps are informational** — deleted cells happen normally but are worth noting
- **Unexecuted cells are moderate** — could be intentional (documentation) or forgotten

---

## 12. Test Strategy

### Unit tests (implemented)

- `test_dimensions.py` — unit classification, compatibility, conversion, dilution validation
- `test_concentration.py` — dilution chains, lineage tracking, error detection
- `test_notebook_parser.py` — AST extraction, dependency graphs, fixture parsing
- `test_staleness.py` — execution ordering, hidden state, gaps
- `test_scoring.py` — component scoring, composite grades

### Notebook fixtures

- `simple_dilution.ipynb` — correct, linear, no issues (baseline)
- `stale_notebook.ipynb` — out-of-order, hidden state, gaps (pathological)
- Future: `serial_dilution.ipynb`, `unit_mismatch.ipynb`, `purity_correction.ipynb`

### Concentration edge cases to test

- Mixed molar/mass concentration in same chain
- Purity < 1.0 corrections
- Molecular weight conversions (g/mol → mol/L)
- Very small concentrations (nM range precision)
- Very large dilution ratios (1:10000)
- Volume unit mixing (mL/µL in same step)

### Integration tests (future)

- End-to-end CLI invocation against fixtures
- JSON output schema validation
- Exit code verification
- Large notebook performance benchmarks

### Playwright tests (future)

- JupyterLab extension UI testing
- Inline warning rendering
- Score badge display

---

## 13. Example Workflows

### Analytical chemist: Standard curve preparation

```bash
# Scientist saves notebook after preparing calibration standards
$ chemverify check calibration_prep.ipynb

# CI runs on PR
$ chemverify report calibration_prep.ipynb --format json | jq '.score.overall'
0.95

# Score above threshold → PR mergeable
```

### Pharmaceutical scientist: Method validation

```bash
# Verify concentration lineage for regulatory submission
$ chemverify lineage method_validation.ipynb

# Check dimensional consistency of all solution preparations
$ chemverify dimensions method_validation.ipynb

# Generate audit-ready report
$ chemverify report method_validation.ipynb --format json > verification_record.json
```

### QA reviewer: Notebook audit

```bash
# Batch verify all notebooks in submission
$ find . -name "*.ipynb" -exec chemverify check {} \;

# Flag notebooks below threshold
$ chemverify report notebook.ipynb --format json | jq 'select(.score.overall < 0.8)'
```

### CI pipeline integration

```yaml
# .github/workflows/notebook-qa.yml
- name: Verify notebooks
  run: |
    for nb in notebooks/*.ipynb; do
      chemverify report "$nb" --format json > "${nb%.ipynb}_report.json"
    done
    # Fail if any notebook scores below threshold
    jq -e '.score.overall >= 0.8' *_report.json
```

---

## 14. Open-Source Strategy

### Community positioning

`chemverify` occupies a unique niche: **scientific computation verification infrastructure**. No existing tool combines:
- Chemistry-aware dimensional analysis
- Notebook execution semantics
- Reproducibility scoring
- Provenance tracking

Closest neighbors:
- `pint` (units only, no verification)
- `nbval` (output comparison only)
- `nbqa` (code quality only, not scientific correctness)
- `papermill` (parameterization, not verification)

### Contributor strategy

1. **Chemistry domain experts** — unit definitions, workflow patterns, edge cases
2. **Notebook tooling engineers** — parsing, AST analysis, extension development
3. **QA/regulatory professionals** — audit trail requirements, compliance patterns
4. **Data scientists** — workflow patterns, integration needs

### Roadmap structure

Quarterly milestones with clear capability boundaries:
- Q3 2026: Core engine (current MVP)
- Q4 2026: Dimensional extraction from code
- Q1 2027: JupyterLab extension
- Q2 2027: Multi-notebook lineage, environment comparison

---

## 15. Future Roadmap

### Near-term (3-6 months)

- **Unit extraction from code** — pattern-based and AST-based inference of units from variable names, comments, and Pint usage
- **Concentration graph visualization** — networkx → graphviz rendering of dilution chains
- **SARIF output** — GitHub code scanning integration
- **Pre-commit hook** — verify notebooks before commit

### Medium-term (6-12 months)

- **JupyterLab extension** — inline staleness warnings, score badge, cell-level provenance display
- **Deterministic replay** — re-execute notebook and compare outputs to stored outputs
- **Environment diff** — compare environment at verification time vs. current
- **Multi-notebook lineage** — track concentration definitions across imported notebooks
- **SQLite provenance store** — persistent lineage history

### Long-term (12+ months)

- **Chemistry-aware AI reviewer** — LLM consumes deterministic evidence to explain violations in plain English
- **Assay template validation** — verify notebook conforms to expected preparation pattern
- **Notebook time-travel** — reconstruct notebook state at any previous verification point
- **Regulatory report generation** — produce GxP-compliant verification documentation
- **Cross-language support** — R notebooks, Julia notebooks

---

## 16. Risk Analysis

### Scientific risks

| Risk | Severity | Mitigation |
|------|----------|-----------|
| Unit definition errors | High | Extensive test suite, Pint as authority |
| False positives (flagging correct code) | Medium | Conservative thresholds, clear messaging |
| False negatives (missing real issues) | High | Comprehensive test fixtures, community review |
| Precision loss in unit conversion | Low | Use Pint's arbitrary precision where needed |

### Chemistry ambiguity risks

| Risk | Severity | Mitigation |
|------|----------|-----------|
| Ambiguous variable names (is `c` concentration or speed of light?) | Medium | Context-aware heuristics, user annotation |
| Implicit assumptions (room temperature, atmospheric pressure) | Medium | Document known limitations |
| Non-standard unit abbreviations | Medium | Extensible unit registry |

### Adoption risks

| Risk | Severity | Mitigation |
|------|----------|-----------|
| Scientists don't use Pint/typed quantities | High | Work with raw floats + comments/names |
| Notebooks too large for static analysis | Low | Streaming parser, lazy evaluation |
| Competing with "good enough" (manual review) | Medium | CI integration makes it zero-friction |

### Performance risks

- Notebook parsing: O(cells) — negligible for typical notebooks (< 100 cells)
- AST analysis: O(lines) per cell — fast for typical cell sizes
- Dilution validation: O(chain_length) — trivial
- Dependency graph: O(cells × variables) — manageable

---

## 17. Commercialization Possibilities

### Enterprise scientific reproducibility

- **Notebook CI for pharma** — gate notebook submissions on verification scores
- **Audit trail service** — persistent provenance for regulated workflows
- **Team-wide reproducibility dashboards** — aggregate scores across projects

### Regulated workflow tooling

- **21 CFR Part 11 support** — electronic signatures + verification records
- **GxP compliance reports** — automated verification documentation
- **Method validation packages** — pre-built verification templates

### Scientific workflow observability

- **Notebook health monitoring** — track reproducibility trends over time
- **Alert on drift** — notify when notebooks degrade below threshold
- **Team analytics** — which notebooks, which users, which patterns produce failures

### Pricing model possibilities

- **Open core** — CLI free, enterprise features (dashboard, SSO, audit trail) paid
- **Usage-based** — free for < 100 notebooks/month, tiered above
- **Platform** — self-hosted enterprise appliance for regulated environments

---

## 18. Initial Implementation Plan

### First week

| Day | Deliverable |
|-----|------------|
| 1 | Repository scaffolding, pyproject.toml, CI (DONE) |
| 2 | Dimensional analysis engine with dilution validation (DONE) |
| 3 | Notebook parser with AST-based dependency graph (DONE) |
| 4 | Staleness detection and hidden state analysis (DONE) |
| 5 | CLI with Rich output + JSON export (DONE) |

### First month

| Week | Milestone |
|------|-----------|
| 1 | Core engine + CLI (COMPLETE) |
| 2 | Unit extraction patterns, more notebook fixtures, edge case tests |
| 3 | Concentration lineage inference from notebook code |
| 4 | Pre-commit hook, GitHub Action for notebook verification |

### First 10 GitHub issues

1. **Unit extraction from variable names** — infer units from `_mM`, `_uL` suffixes
2. **Unit extraction from comments** — parse `# mol/L` annotations
3. **Pint usage detection** — recognize `ureg.molar` patterns
4. **Serial dilution fixture** — 7-point calibration curve notebook
5. **Molecular weight conversion detection** — find MW transformations
6. **Purity correction detection** — find purity factor applications
7. **Pre-commit hook** — `chemverify check` as pre-commit
8. **Threshold CLI flag** — `chemverify check --min-score 0.8`
9. **SARIF output format** — for GitHub code scanning
10. **Concentration graph visualization** — DOT/SVG output

### Implementation ordering

```
Phase 1 (done): parse → detect → score → report
Phase 2 (next): infer units → build concentration graph → validate dimensions
Phase 3 (then): visualize → integrate → extend
```

---

## Summary

`chemverify` is a deterministic verification engine that treats chemistry notebooks as auditable computational artifacts. It provides dimensional analysis, concentration lineage tracking, stale-output detection, and reproducibility scoring — filling a gap that no existing tool addresses.

The architecture is deliberately **engine-first, AI-later**: the core value is symbolic, reproducible, auditable verification. LLMs may eventually explain violations, but they never produce verdicts.

The MVP is small, working, tested, and immediately useful in CI pipelines.

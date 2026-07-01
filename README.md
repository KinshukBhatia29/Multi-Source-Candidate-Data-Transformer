# Multi-Source Candidate Data Transformer 

A robust, type-safe, and explainable pipeline written in Python 3. It ingests candidate profiles from multiple structured and unstructured sources, merges them into a single canonical record using Union-Find clustering, resolves attribute conflicts with reliability weights, logs comprehensive data provenance ledgers, and projects/validates output formats using dynamic **Pydantic** models.

Built for the **Eightfold Engineering Intern (Jul–Dec 2026) Assignment**.

---

## Setup Instructions

### 1. Create and Activate Virtual Environment
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Dependencies
Install all required validation and testing libraries:
```bash
pip install -r requirements.txt
```

---

## Execution Guide

### 1. Run Pipeline to get Canonical Output
Ingest all candidates from the inputs directory and print the consolidated canonical profile structures directly to the terminal:
```bash
python3 cli.py --inputs ./sample_inputs
```

### 2. Run Pipeline with Custom Config Projection
Project the merged candidates into a client-shaped JSON structure (as specified by `custom_config.json`) and save the validated results to `output.json`:
```bash
python3 cli.py --inputs ./sample_inputs --config ./sample_inputs/custom_config.json --output ./output.json
```

### 3. Run Automated Pytest Suite
Execute all unit tests covering normalizations, clustering DSU, field-level conflict resolution, chronology constraints, path mapping, and Pydantic validation:
```bash
PYTHONPATH=. pytest tests/test_transformer.py
```

---

## Input Formats Handled

This project processes **5 different input types** (2 structured and 3 unstructured):

### Structured Sources
- **ATS candidates (`ats_candidates.json`)**: Contains JSON candidate profiles with custom schemas (`candidate_full_name`, `prev_employer`, etc.).
- **Recruiter exports (`recruiter_export.csv`)**: Contains structured spreadsheet rows with CSV headers.

### Unstructured Sources
- **GitHub profile mock (`github_alice.json`)**: Raw developer details, top repository languages, and social links.
- **LinkedIn copy-paste dumps (`linkedin_charlie.txt`)**: Free-text LinkedIn profile copy-pastes.
- **Recruiter notes (`recruiter_notes_bob.txt`)**: Free-form text summaries containing contact details, work histories, dates, and skills.

---

## Key Python Implementation Details

### 1. Deterministic Identity Clustering (DSU)
The engine groups raw profiles representing the same candidate using a Disjoint Set Union (DSU) finder in [merger.py](file:///Users/kinshukbhatia/Desktop/Transformer/src/merger.py). Candidates are matched if they share at least one normalized email, normalized phone, LinkedIn profile link, or GitHub username. 

### 2. Conflict Resolution Hierarchy
When fields conflict, values are resolved using source confidence weights:
- **ATS JSON**: `0.95`
- **LinkedIn Profile Txt**: `0.90`
- **GitHub JSON**: `0.85`
- **Recruiter CSV**: `0.80`
- **Recruiter Notes Txt**: `0.60`

Single values default to the highest confidence source. Arrays (emails, phones, skills) are concatenated, normalized, and deduplicated.

### 3. Probabilistic Skill Merging
If a candidate has a skill mentioned in multiple files, the skill confidence increases. The merger computes a probabilistic OR:
$$C = 1 - \prod (1 - c_i)$$
capped at `0.99`. If a skill is listed in both Recruiter Notes ($0.60$) and GitHub API ($0.85$), the consolidated confidence becomes $1 - (1-0.6) \times (1-0.85) = 0.94$.

### 4. Dynamic Pydantic Schema Validator
The projection layer compiles a custom validation schema model from the runtime configuration using Pydantic's `create_model` function at runtime in [projector.py](file:///Users/kinshukbhatia/Desktop/Transformer/src/projector.py). This guarantees that projected candidate records adhere strictly to client requirements prior to output, rejecting invalid structures or missing keys.

# Pharmacy Refill Assistant — Group 145
**BITS Conversational AI · S1-26_AIMLCZG521 · Assignment 1 (Phase I)**

A task-oriented conversational assistant for fictional patients. It looks up a synthetic prescription, checks remaining refills and stock, asks for pickup or delivery, and records one mock refill after explicit confirmation. Gemma 3 1B Instruct is the default NLU; no real drugs, patient records, payment, or medical advice.

## 1. Run in BITS lab environment
Use a Python 3.10–3.12 environment; a GPU runtime is recommended. The repository contains no model weights. On Hugging Face, log in, accept the Gemma terms at https://huggingface.co/google/gemma-3-1b-it and create a read token. Use a terminal in the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
# Set a read token securely without putting it in source or command history:
read -s -p 'HF token: ' HF_TOKEN; export HF_TOKEN; echo
python -m pharmacy.cli
```

For Windows use `.venv\Scripts\activate` and set the token through a secure environment variable. If BITS lab environment provides a preconfigured torch/CUDA environment, use the matching PyTorch installation and record the actual versions; don't blindly downgrade working CUDA packages. `GEMMA_REVISION` can be set to the resolved commit hash captured by `evaluate.py` for reproducibility. `.env.example` documents environment variables; it is not automatically loaded. If using offline cached weights, make sure the model is available before starting.

Optional browser interface (forward the port using the institutional environment's approved mechanism):

```bash
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

Try `Refill RX1001 for pickup`, `Make it delivery instead`, `confirm`. To test again with clean inventory, use a **new** database path: `python -m pharmacy.cli --db demo2.sqlite`. For Streamlit export `PHARMACY_DB=demo2.sqlite`. New chat clears the session, not the database. Do not delete a shared database while the app is running.

## 2. Run tests and evaluation
The unit tests and deterministic offline baseline need only Python's standard library:

```bash
python -m unittest discover -v
python evaluate.py --nlu rules --repeats 3 --out evidence
python -m pharmacy.cli --nlu rules --db baseline.sqlite
```

The required Gemma end-to-end evaluation, after installing and authorizing the model:

```bash
python evaluate.py --nlu gemma --repeats 3 --out evidence
python -m pip freeze > evidence/environment_versions.txt
```

The runner checks each expected response substring and number of persisted requests after **each** turn, not just the final answer. It exits nonzero if any scenario fails; read actual failed outputs, improve the implementation, rerun, and keep truthful evidence. Every scenario has an isolated seeded database. Report scenario pass rate, confirmed-write accuracy and no-write violations, and measured latency (mean/median/p95). Timings include application turn execution, exclude model startup, and use sequential batch size 1. The first turn can be cold; separate warm-up if comparing performance. No quantization is applied. CPU uses FP32, CUDA uses BF16 when supported, otherwise FP16. Greedy generation, maximum 96 new tokens. `evidence/rules*` is actual offline test evidence, not a Gemma or BITS lab environment result. `app.py` and live Gemma have not been executed in the authoring environment.

### Test fixtures
| ID | Item | Refills | Stock | Delivery |
|---|---|---:|---:|---|
| RX1001 | DEMO-A | 2 | 5 | Yes |
| RX1002 | DEMO-B | 1 | 3 | Yes |
| RX1003 | DEMO-C | 0 | 4 | Yes |
| RX1004 | DEMO-D | 2 | 0 | Yes |
| RX1005 | DEMO-E | 1 | 2 | No |
| RX9999 | Missing | — | — | — |

## 3. Architecture / repository
```
app.py                 Streamlit UI (optional)
pharmacy/cli.py        terminal UI
pharmacy/nlu.py        Gemma prompt, JSON validation, offline rule baseline
pharmacy/dialogue.py   state, corrections, confirmation, response templates
pharmacy/backend.py    SQLite lookup and atomic request transaction
 data/prescriptions.json  fictional seed records
 tests/scenarios.py    15 scenario definitions
 tests/test_core.py    unit and integration assertions
 evaluate.py           replay, expected/actual evidence, metrics and metadata
 evidence/             genuine offline logs, JSON, CSV, transcripts
 docs/                 report, evidence checklist, video outline and editable report source
 BITS lab environment_Demo.ipynb  notebook runbook
```
Gemma extracts a structured intent and slots. The Python dialogue manager performs the tool calls; it doesn't allow the model to write or supply inventory/receipt data. Responses are templated from backend records. Exact confirmation is deliberately handled outside the LLM. A correction invalidates the previous review; a changed prescription clears fulfillment. SQLite transactions revalidate inventory and compare the reviewed snapshot; one unit and one refill are reserved together. Unique review token prevents duplicate actions. This is a Phase I mock, not a production pharmacy or patient-facing application.

## 4. Submission / team ownership
Do not submit unchanged: the assignment requires individual contributions and the ability to explain/defend work. Each member should adapt and validate one module, make their own commits, and record their own demonstration. See `docs/TEAM_AND_SUBMISSION.md`. Fill identity and evidence placeholders in report source and regenerate the PDF (`python -m pip install reportlab==4.4.0; python docs/build_report.py`). Add actual BITS lab environment screenshots and live results (runner automatically incorporates Gemma JSON if present); report builder reads `docs/submission_details.json`. Do not claim a run that failed or never happened.

After real member commits, create the repository snapshot:
```bash
git tag assignment-1
git push origin main
git push origin assignment-1
```
Create the GitHub repo and configure `origin` yourself or use your institution's Git workflow; grant faculty access. Keep the same repository for Phase II. Record/upload the 12–20 minute video to Microsoft Stream and verify faculty permissions. No GitHub/Stream publication or institutional access is performed by this package.

## References and disclosure
- BITS, Assignment 1 – Conversational AI, Phase I, Appendix A group 145 and D1–D5.
- Google, Gemma 3 1B IT model card: https://huggingface.co/google/gemma-3-1b-it
- Hugging Face, Gemma 3 integration: https://huggingface.co/blog/gemma3
- Transformers chat templates: https://huggingface.co/docs/transformers/chat_templating
- Python SQLite API: https://docs.python.org/3/library/sqlite3.html
- Streamlit chat interface: https://docs.streamlit.io/develop/api-reference/chat

ChatGPT materially assisted the initial implementation, test design, documentation and report generation. Offline results were produced by executing the bundled code; Gemma and BITS lab environment execution, team work, evidence and review remain to be performed and documented by the students.

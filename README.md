# Smart Mystery Detective

AI-based crime investigation and reasoning interface. The application reads classifications from the OWL ontology through Owlready2 and the HermiT reasoner; the interface does not calculate suspect classifications itself.

## Requirements

- Python 3.9+
- Java installed and available on PATH (required by HermiT)
- Python packages listed in `requirements.txt`

## Run

```bash
pip install -r requirements.txt
python server.py
```

Open `http://127.0.0.1:5050` in your browser. Do not double-click `static/index.html`: the page needs the Python server.

On Windows you can also double-click `run.bat` (macOS/Linux: `./run.sh`). To use another port, set the `PORT` environment variable.

## Application features

- Dashboard, Crime Scene, Suspects, Evidence, and Investigation Results pages.
- Evidence board showing links between suspects and evidence.
- Add evidence and edit its status, role, reliability, and linked suspect.
- Search/filter on the Suspects and Evidence pages.
- Suspect detail view showing ontology-linked motives, alibis, accounts, access locations, and evidence.
- HermiT re-runs after investigator changes.
- Investigator changes are saved in the local SQLite database `investigation.sqlite3`, so they remain after restarting the server.
- Use **Reset data** in the header to remove all investigator changes and return to the original ontology state. This also clears the local SQLite change log.

## OWL ontology

`ontology.owl` is the ontology loaded by `engine.py`. The expected classification classes are:

- `HighPriorityForInvestigation`
- `CandidateForFurtherInvestigation`
- `AccountAssociatedWithAnomaly`
- `DocumentedInterest`
- `AlibiNeedsVerification`
- `RoutineAccessOnly`
- `NoSupportedFlag`

If the classification classes are absent, the engine uses its development stand-in rules. When the classes are present, the engine uses the ontology's axioms and HermiT inferences.

## Notes

- Classification means investigative priority, not guilt or proof of wrongdoing.
- The SQLite database is created automatically beside `server.py` on first run.
- If HermiT fails to start, check that Java is installed and that `pip install -r requirements.txt` completed successfully.

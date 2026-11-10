# AdverseIQ frontend

Next.js 14 static export for a synthetic-data medication-safety research prototype. The application offers Rapid Check, Mechanism Trace and Mystery Solver through one backend pipeline.

```powershell
npm.cmd install
npm.cmd run dev
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
```

Set `NEXT_PUBLIC_API_BASE_URL` in `.env` using `.env.example`. No provider credential belongs in the frontend. Fonts are bundled locally so production builds do not need Google Fonts access. Netlify continues to publish `out`.

Synthetic inputs are held in React memory only. No browser local storage, cookies for cases, patient identifiers or automatic saving are used. Inputs are posted to the backend and may be sent to Groq and medication-information services. Users must acknowledge synthetic data before live requests. Do not enter real patient information.

The three actions are distinct: load synthetic inputs, run live analysis, view preloaded illustration. Only the explicit illustration action can use the packaged offline fixtures. Live errors and premature SSE closure never substitute a demonstration result. Cancellation and generation IDs prevent an older request from overwriting a newer case.

Choose the mode before loading or running a case. Loading inputs preserves that selection; the three teaching scenarios each have a packaged illustration for every mode. Rapid Check shows known interactions and brief context, Mechanism Trace shows ordered causal steps with symptom/timeline fit, and Mystery Solver shows ranked competing explanations and the reasoning tree. Symptoms are optional for Rapid Check. The client rejects responses that mix these output contracts or disagree with the submitted mode.

The client validates version 2 results before rendering. Source identity, canonical relation support and unaudited model narrative are distinguished. Qualitative evidence labels replace diagnostic confidence percentages. The hypothesis tree also has equivalent text above it. Structured observations preserve present/absent/unknown states. Free-text symptoms do not trigger deterministic safety rules.

The prominent synthetic-data warning banner has been removed from the analysis workspace. The existing test-data acknowledgment and report caveats remain. The Agents Live tab opens during a live run and shows timestamped backend activity for medication normalization, safety rules, pair lookup, evidence retrieval, the selected analysis mode, verification and report preparation. Only explicit completion events mark work done. Cancelled/interrupted runs retain their activity history; new cases clear it. Preloaded illustrations do not produce a simulated activity stream. Successful runs open Results, with the live log still available in its tab.

Regenerate `src/data/illustrations.json` from the backend with `python scripts/build_illustrations.py`; do not maintain a second independent set of medical conclusions. PDF/JSON downloads use server-side export verification and the exact analyzed input snapshot.

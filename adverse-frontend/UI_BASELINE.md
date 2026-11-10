# AdverseIQ interface baseline

The current interface keeps a dark navy clinical palette, cyan actions, restrained borders, accessible labels and responsive cards. It uses locally bundled fonts and a static Next.js export.

The landing page explains the research prototype, the three workflows, the difference between source identity and claim support, synthetic teaching scenarios, Oman relevance and limitations. It displays no unmeasured performance numbers or claims of clinical validation.

The analysis page separates loading synthetic inputs, running a live analysis and viewing a preloaded illustration. It supports medication/symptom dates, doses, context, measured labs and explicit present/absent/unknown findings. A synthetic-data acknowledgment is required for live requests.

Results show deterministic review warnings, qualitative evidence support, unaudited narrative, competing explanations, missing information, source records and a hypothesis tree with equivalent text content. Processing stages replace raw reasoning streams. PDF and JSON exports use the analyzed input snapshot and backend verification.

Clinical certainty percentages and automatic medication-change advice are not part of this design. Evidence colors label source support, not diagnostic probability or patient safety. The current implementation in src/app and src/components/tree is the authoritative layout.

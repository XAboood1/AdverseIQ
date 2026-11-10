# AdverseIQ implementation flow

```mermaid
flowchart TD
  A[Synthetic case and recorded observations] --> B[Local aliases and optional RxNorm normalization]
  B --> C[Inspect all unique drug pairs in curated corpus]
  B --> D[Independent prototype safety rules]
  C --> E[Bounded PubMed XML retrieval]
  E --> F[One GPT OSS 120B strict JSON call via Groq]
  D --> F
  F --> G[Check source IDs and curated drug relations]
  G --> H[Qualitative evidence labels and uncertainty]
  H --> I[Result and hypothesis tree]
  I --> J[Reverified PDF and JSON exports]
```

All three workflows use this pipeline. Backend SSE reports processing stages, safety warnings and one final result. It never exposes hidden model reasoning. Provider failure does not return a preloaded illustration.

A documented mechanism step is canonical source-checked relation text, not proof of patient causality. Other generated narrative is unaudited. No configured rule firing does not establish safety. The rules and source audit have no independent clinical validation.

The local evaluation compares internal lookup with the full pipeline on frozen synthetic inputs. Six development cases and three teaching illustrations are excluded from the forty-case final set. Results and figures must use actual measured outputs and denominators.

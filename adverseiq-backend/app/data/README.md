# Curated evidence snapshot

Version 2 loads only `curated_corpus.json` and `teaching_cases.json`. The corpus contains a deliberately small set of author source-checked drug relations, source summaries, stable relation/source IDs, and ingredient aliases. Source summaries are paraphrases, not verbatim quotations. Drug-name recognition does not imply interaction coverage.

Legacy generated interactions, unsourced CYP/class/herb tables, demonstration fallbacks, and positional PubMed caches were excluded and removed from the runtime dataset. They can be recovered from Git history for a new source audit; they must not be merged into this corpus automatically. No Supabase data was changed or deleted.

Retained clinical relations were checked against the linked fluconazole and tramadol labels and TGA supplement interaction table. Hunter rule patterns are based on Dunkley et al. (2003). Safety warning sources are linked in the corpus. This is an author source audit, not independent clinical validation.

New relations need an exact authoritative source identifier, source passage/summary, drug names, conditional context, and an updated corpus version. A PubMed record alone verifies identity; it does not verify a new mechanistic claim. Spontaneous adverse-event reports cannot establish causality or incidence and are not used here as confirmed interaction records.

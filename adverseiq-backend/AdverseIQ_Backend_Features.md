# AdverseIQ backend behavior

The current implementation contract is documented in README.md and the generated FastAPI OpenAPI schema. The version 2 service normalizes names, checks all pairs in a small source-linked corpus, retrieves bounded PubMed XML evidence, calls one Groq model, verifies structured relations, runs independent prototype safety rules, and returns a single result with provenance.

All three modes are application workflows using the same model. They do not represent separate model experiments or clinical-grade diagnostic services. Preloaded illustrations are isolated from live inference and excluded from evaluation. Generated prose remains unaudited unless it is replaced with canonical curated relation text. Saved-case features, real clinical deployment and integrations are deferred.

See evaluation/README.md for the frozen comparison protocol, source-audit workflow and limitations. Do not cite historical feature descriptions or demo percentages as evidence of measured performance.

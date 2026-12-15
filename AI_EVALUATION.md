# AI Evaluation — CampusFind

- Date: 2026-12-15
- Configured model: gemini-3.5-flash
- Mode: Live Gemini with production fallback
- Dataset: 16 listing notes and 10 matching scenarios (synthetic, manually labeled).

## Method

The evaluation calls the existing cleanup and score_candidates functions. Listing accuracy compares category, type, location and date with predetermined labels. Matching accuracy requires exactly the expected set of candidates above the production threshold; no-match cases must return no accepted candidates. A heuristic-only baseline is evaluated on the same dataset. Latency includes local processing and any network request, but excludes the configured delay. Validity checks cover selected structural rules, not factual faithfulness.

| Metric | Result |
|---|---|
| cleanup end-to-end accuracy | 100.0% (16/16) |
| cleanup Gemini-produced accuracy | 100.0% (12/12) |
| cleanup heuristic baseline accuracy | 100.0% (16/16) |
| cleanup Gemini-produced average latency | 4.874 s |
| Listing category accuracy (all cases) | 100.0% (16/16) |
| Listing type accuracy (all cases) | 100.0% (16/16) |
| Listing locationName accuracy (all cases) | 100.0% (16/16) |
| Listing date accuracy (all cases) | 100.0% (16/16) |
| matching end-to-end accuracy | 40.0% (4/10) |
| matching Gemini-produced accuracy | 100.0% (4/4) |
| matching heuristic baseline accuracy | 0.0% (0/10) |
| matching Gemini-produced average latency | 10.382 s |
| Matching top-result/no-match accuracy | 60.0% (6/10) |
| gemini result rate | 61.5% (16/26) |
| fallback result rate | 38.5% (10/26) |
| error result rate | 0.0% (0/26) |
| empty result rate | 0.0% (0/26) |
| mixed result rate | 0.0% (0/26) |
| unknown result rate | 0.0% (0/26) |
| Selected output validity | 100.0% (26/26) |

## Limitations

Synthetic examples are not representative of all campus reports; several matches intentionally share exact identifying details. Results are for the hybrid production pipeline, including heuristic prefiltering and output repair, not raw Gemini alone. A Gemini source label can still include repaired fields. Empty results cannot establish the AI source. This test does not exercise database persistence, frontend behavior, or alert delivery. Review generated descriptions manually for invented details. Do not claim live Gemini performance from an offline run or if no Gemini results were produced.

## Why this approach

Structured Gemini output can interpret unstructured student notes and compare identifying details, while the heuristic baseline keeps the application usable when the AI service is unavailable. This evaluation compares both approaches using the same labeled inputs.

Detailed case-level outputs are saved in ai_evaluation_results.json.

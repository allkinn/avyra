# Scoring methodology

AVYRA reports two independent scores. They must not be combined into a single quality ranking.

## 1. Relevance score

The current relevance score is a weighted screening heuristic:

| Component | Weight | Current signal |
|---|---:|---|
| Topic | 0.30 | Research-profile and cluster keywords matched in title/abstract/venue |
| Method | 0.25 | Research-profile and cluster methods matched in title/abstract/venue |
| Object/system | 0.20 | Explicit object terms or a limited fallback from configured cluster keywords |
| Variables/metrics | 0.15 | Research-profile variable/parameter terms matched in title/abstract/venue |
| Recency | 0.10 | Year-based decay over a six-year range |

Each term-coverage component is a simple fraction of matched configured terms, limited to a maximum of eight terms. An exact method or object term in the title receives a small component boost. The weighted sum is reported on a 0–100 scale.

A high score means metadata text overlaps with the configured research profile. It does not mean the paper is experimentally strong, unbiased, reproducible, or suitable to cite. The current method is lexical, not semantic embedding similarity. The recency component is year-based.

## 2. Evidence quality score

The LLM assesses five dimensions:

| Dimension | Weight |
|---|---:|
| Experimental design | 0.25 |
| Experimental validation | 0.25 |
| Method clarity | 0.20 |
| Reproducibility | 0.15 |
| Publication traceability | 0.15 |

For each proposed score, the model must provide page-numbered quotations. AVYRA normalizes whitespace and case, then checks whether the quote appears in the extracted text of the cited page. Only dimensions with at least one matching quote are eligible for aggregation.

The evidence score is withheld until at least three of five dimensions have verified quotations. For eligible analyses, original weights are re-normalized over verified dimensions:

S_E = sum(w_i * s_i for i in V) / sum(w_i for i in V)

where V is the set of verified dimensions, w_i is the configured dimension weight, and s_i is the LLM-proposed dimension score.

Quote matching verifies textual presence, not whether the quote logically justifies the score. Model interpretation can still be incorrect despite a verified quote. PDF extraction can omit tables, figures, symbols, and scanned content. LLM scores are not calibrated against expert reviewers. Publication traceability is bibliographic transparency, not journal prestige, impact factor, or quartile.

Human review remains mandatory before using a score as a research conclusion.

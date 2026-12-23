# Scholarly data sources

AVYRA uses scholarly metadata APIs to discover records. These APIs do not guarantee that every record has an abstract, PDF, or exact publication date.

| Provider | AVYRA integration | Typical fields |
|---|---|---|
| OpenAlex | Works search with publication-date filter | Title, DOI, year/date, authors, venue, abstract where indexed, citations, Open Access URL |
| Crossref | Bibliographic Works query and date/type filters | DOI, title, authors, dates, venue, abstract when deposited, update/retraction relation |
| Semantic Scholar | Graph API paper search | Title, year/date, abstract, authors, venue, DOI, citations, Open Access PDF link |

## Provider behavior

- OpenAlex receives the user-authored query and publication-date filter.
- Crossref and Semantic Scholar receive a simplified plain-text query because their query behavior differs from OpenAlex Boolean search.
- Semantic Scholar results that expose only a year cannot always be checked exactly against a day-level boundary; AVYRA flags uncertain boundary records.
- Provider coverage and metadata completeness differ.
- Citation counts are metadata context, not a direct measure of research quality.

## ScienceDirect and institutional access

ScienceDirect is not wired into the current discovery pipeline. Download articles through legitimate institutional access where permitted, then import their PDF into AVYRA. An API key alone does not grant subscription full-text entitlement.

## Search audit recommendations

For formal academic use, retain exact queries, date windows, provider names, timestamps, raw and deduplicated counts, inclusion/exclusion rules, publisher record checks, and dates when retraction status was checked.

AVYRA stores selected queries, sources, date windows, run result counts, and provider error logs. It is not yet a complete PRISMA workflow manager.

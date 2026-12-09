# Architecture: education search index

## Purpose and domain

The service indexes education resources, courses, and cohorts for local catalog discovery. A document has a unique ID, kind, title, description, subject, level, cohort ID, and a set of tags. Validation rejects incomplete documents and malformed query/filter arguments before persistence or search.

## Storage and indexing

SQLite stores canonical JSON documents and a normalized inverted term table. Each term row records the document, text field, and within-field frequency. Indexing uses one write transaction to upsert the document, remove its former term rows, and insert the replacement terms, so updates cannot leave stale searchable words. A database index on term keeps candidate lookup efficient.

The tokenizer extracts Unicode alphanumeric terms and case-folds them. Search retrieves documents containing any distinct query token, calculates inverse document frequency and normalized term-frequency contributions, and applies field weights (title, subject, tags, description). Stable tie-breaking makes equal scores deterministic. Kind, subject, level, cohort ID, all-requested-tags, and result-count filters are applied to validated catalog metadata.

## API and boundaries

- `index_document(document)`: validate and atomically insert or replace a catalog entry.
- `search(query, ...)`: return ranked documents with a relevance score and optional catalog filters.
- `__main__`: in-memory sample catalog and search.

This is a deterministic lexical search component, not a semantic search service. It does not provide authorization, stemming, typo tolerance, distributed indexing, or an external API.

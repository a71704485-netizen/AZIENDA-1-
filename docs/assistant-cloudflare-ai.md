# Read-only ERP assistant

The assistant uses Cloudflare Workers AI model `@cf/zai-org/glm-4.7-flash` through a backend
authenticated Worker gateway. The model has function calling and a 131,072-token context
window. It receives only registered read-only search tools and never receives database
credentials or unrestricted database access.

The backend derives the active company and user permissions from the authenticated session.
Browser history is stored separately by user and active company in `localStorage`; legacy
database sessions are not read or modified.

Cloudflare documents 10,000 Neurons per day for Workers Free, reset at 00:00 UTC, and 300
text-generation requests per minute. `@cf/zai-org/glm-4.7-flash` is listed at 5,500 Neurons
per million input tokens and 36,400 per million output tokens. Workers Paid can charge
$0.011 per 1,000 Neurons above the free allocation.

The gateway defaults to disabled and requires explicit zero-cost confirmation. No provider,
billing, database, or deployment configuration is activated by this change.

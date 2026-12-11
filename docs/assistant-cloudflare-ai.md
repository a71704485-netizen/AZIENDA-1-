# Read-only ERP assistant

The assistant uses Cloudflare Workers AI model `@cf/zai-org/glm-4.7-flash` through a backend
authenticated Worker gateway. Cloudflare lists function calling, zero data retention, and a
131,072-token context window for this model. It receives only registered read-only search
tools and never receives database credentials or unrestricted database access.

The backend derives the active company and user permissions from the authenticated session.
Browser history is stored separately by user and active company in `localStorage`; legacy
database sessions are not read or modified.

Cloudflare documents a free allocation of 10,000 Neurons per day, reset at 00:00 UTC, and
300 text-generation requests per minute. The model pricing is 5,500 Neurons per million
input tokens and approximately 36,364 Neurons per million output tokens. The model is not
among Cloudflare's models requiring a paid billing method.

This is not a guaranteed R0 service on every Cloudflare account. Cloudflare charges
$0.011 per 1,000 Neurons above the free allocation on Workers Paid; only Workers Free avoids
those overage charges, and requests stop when the free quota is exhausted. Application code
cannot verify the account's plan or billing settings. Keep `ZERO_COST_MODE` disabled and do
not enable the backend until an account owner has confirmed the account is on Workers Free
with no paid billing configuration. The backend also requires an explicit zero-cost
confirmation and has no paid-provider fallback.

The Worker `workers.dev` endpoint is enabled for reachability, but inference remains disabled
until configured. No provider, billing, database, or deployment configuration is activated
by this change.

References: [pricing and free allocation](https://developers.cloudflare.com/workers-ai/platform/pricing/),
[model capabilities and pricing](https://developers.cloudflare.com/workers-ai/models/glm-4.7-flash/),
[inference rate limits](https://developers.cloudflare.com/workers-ai/platform/limits/).

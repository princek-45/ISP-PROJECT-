# PreFile Supabase cloud demo
Database and Edge Function: project gfqctpfsuegnfctsvxrw (Mumbai), hosted API https://gfqctpfsuegnfctsvxrw.supabase.co/functions/v1/prefile-api/health
Frontend: https://prefile-isp-project.vercel.app/ (Vercel), original index.html unchanged.
- Migrations are the database schema and server-only atomic workflow functions already applied to the hosted project. Row-level security is enabled and direct anonymous/authenticated table privileges are revoked, so everything goes through the authenticated API.
- Documents are private; file links require bearer authentication and expire after 60 seconds.
- Cloud API uses Supabase Auth, not the original local password/session database. Use email to sign in the first time after confirmation. Staff accounts must be individually created by the project administrator in Authentication, then assigned a public.users role (officer, legal, signatory, admin) using the Dashboard after first login/profile creation. Do not give staff roles to public users.
- In Authentication > URL Configuration set Site URL to https://prefile-isp-project.vercel.app and add https://prefile-isp-project.vercel.app/login.html as an allowed redirect. Configure SMTP and email delivery before inviting other users. Hosted email confirmation and password recovery have not yet been tested; self-service password recovery is not implemented in this adapter.
- No real or local password/customer data copied. Use only fictional training documents. The original local Python/Gemini/OCR workflow is retained. This cloud adaptation uses conservative text-only PDF extraction, Gemini-assisted review suggestions and deterministic demo rules, lacks OCR and original styled reports, and is not equivalent to the full original workflow. Not legal advice or a tool for real filings.
- No secret keys belong in the frontend or repository. Edge uses the hosted secret server-side and explicitly verifies all non-public requests. Frontend includes only the publishable key. Localhost uses the original Python server.
- Health, database connection, RLS and unauthenticated rejection were checked. End-to-end email confirmation, staff and workflow still need real-account acceptance testing.


## Google OAuth
- Google sign-in uses a same-tab PKCE authorization-code flow. New Google profiles are customers by default; staff must be independently assigned a staff role by the project administrator. The verified server profile determines portal access.
- Google Cloud Console: create a Web application OAuth client and configure the consent screen. Limit scopes to openid, email and profile. Authorized JavaScript origin: https://prefile-isp-project.vercel.app ; authorized redirect URI: https://gfqctpfsuegnfctsvxrw.supabase.co/auth/v1/callback
- Supabase Authentication > Providers > Google: enable Google and enter the Client ID and Client Secret directly in the dashboard; **do not commit the Google client secret**. Do not disable nonce checks or permit unverified email addresses.
- Supabase Authentication > URL Configuration: add https://prefile-isp-project.vercel.app/auth-callback.html as an exact allowed redirect; set Site URL to https://prefile-isp-project.vercel.app and retain the existing login.html confirmation redirect.
- The Google button is enabled automatically when the Google provider is enabled in the hosted project. It is restricted to the live production origin, so preview/local builds do not start a cross-origin OAuth transaction. Password login remains in place.


## Gemini-assisted review (hosted)
- In Supabase Edge Functions > Secrets, set `GEMINI_API_KEY` to a Google AI Studio key. Never commit or print it.
- At Check 1 approval, the rule reader computes all five agents' results first. A single bounded call to `gemini-3.5-flash-lite` selects one allowed, advisory next-step action per agent. Only static issue codes, agent names and rule statuses are sent; no PDF bytes, filenames, evidence quotes, dates, account values or user identifiers leave the project. Model choices cannot change facts, statuses, blockers, permissions or workflow transitions.
- Missing keys, provider errors, timeouts or invalid choices leave the deterministic workflow intact. The staff PDF's reader line records whether Gemini supplied suggestions or fell back. The prototype remains synthetic-only; no OCR, autonomous filing, or verified legal decisions.
- Run the mocked provider tests with Node 24: `node --test supabase/tests/gemini.test.ts`. Successful real-provider usage still requires a valid key, quota and an approved synthetic case; review `agent_runs.reader` for confirmation.

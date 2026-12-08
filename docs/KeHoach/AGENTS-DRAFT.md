# AGENTS.md | CD-PY Project Rules — Review Draft

**Status:** Draft for ODOO-7 review; not an active replacement for the repository's [root AGENTS.md](../../AGENTS.md). Proposed storage: `docs/KeHoach/AGENTS-DRAFT.md`. Once approved through the team's Git workflow, integrate the agreed rules into the root `AGENTS.md` and adjust relative links for that location. Do not replace the root file or push directly to protected/long-lived branches as part of this draft review.

**Baseline:** CD-PY/CD-PY, `main`, commit `7cabbf413b8b68b94b83bc910f047d9c825c569a`. If this draft conflicts with existing team rules or the approved BRD/Jira acceptance criteria, ask the reviewer to resolve the conflict before implementation.

## 1. Project overview

- **Repository:** CD-PY/CD-PY. **Jira project:** ODOO.
- **Business domain:** multi-event management and CRM. Deliver an installable Odoo Community addon with an integrated AI chatbot, not a standalone chatbot. Do not modify Odoo core.
- Organizers manage events separately, following the six-stage event workflow and five control gates (G1–G5). Visitors discover published events, ask questions and use official registration flows. CRM staff handle qualified leads, review sentiment analysis and approve promotional drafts.
- Before starting, read the assigned Jira issue, approved BRD/SRS (when available), [current agent rules](../../AGENTS.md), [contribution rules](../../CONTRIBUTING.md), [Git flow](../GIT_FLOW.md), [plan template](README.md) and [known issues](../known-issues/README.md). Do not assume that proposed SRS or architecture documents already exist.

## 2. Technology stack

| Area | Baseline |
| --- | --- |
| ERP | Odoo 18 Community; custom installable addons under `addons/` |
| Backend | Python 3.10–3.12 per current agent rules; CI uses Python 3.12 |
| Database | PostgreSQL 16+ per current agent rules; business data through the Odoo ORM |
| AI | Configurable provider/model; `.env.example` defaults to Gemini and `gemini-2.5-flash` |
| Dependencies | Current additional dependencies: `python-dotenv>=1.0.1`, `requests>=2.32.3`; see [requirements.txt](../../requirements.txt) |
| Runtime | Follow the [root README](../../README.md), [environment example](../../.env.example) and [Odoo config example](../../config/odoo.conf.example). Exact version pins, demo runtime and deployment/container strategy require team confirmation. |
| Collaboration | GitHub for changes/review, Jira for scope/acceptance, Drive for course submissions |

The stack above is the project's declared baseline, not a claim that all version combinations or the live Gemini model have been tested.

## 3. Architecture and module scope

Extend `event`, `website_event`, `im_livechat`, `mail` and `crm` only as needed, using `_inherit`, XPath and QWeb inheritance. Keep all project code in approved installable addons. Declare module dependencies and data files in the manifest; add dependencies only when justified.

| Module branch | Responsibility |
| --- | --- |
| `feature/core-ai` | Shared AI client, configuration, safe logging and fallback; implement first |
| `feature/event-workflow` | Six event stages, G1–G5 control gates, multi-event dashboard and organizer Chatter assistance |
| `feature/ai-livechat` | Public event Q&A, verified event context, ORM lookup, public/private separation and human handover |
| `feature/crm-automation` | Qualified lead extraction, chat sentiment and promotional drafts subject to human review |

These are branch/workstream names, not verified addon directory names. Actual technical addon names and boundaries require approved architecture decisions.

- Keep business logic and authorization in model/service code, presentation in views, input validation at controller boundaries and provider-specific logic behind the shared AI integration layer. An LLM is not a database, authorization layer or transaction engine.
- Change only the module and files in the approved plan. Ask before crossing module boundaries, changing shared configuration or expanding scope. For shared documentation, obtain reviewer agreement on scope and target branch.
- Record cross-module decisions in an approved architecture document when created. Distinguish implemented behavior from proposed design.

## 4. Coding conventions

- Follow PEP 8 where applicable: four-space indentation, `snake_case`, grouped imports and focused methods. Follow Odoo conventions for models, recordsets, XML IDs and view inheritance.
- Prefer clear validation and meaningful names. Avoid unrelated refactoring or formatting changes.
- **Odoo ORM performance.** Avoid N+1 queries and repeated `search()`/`search_count()` calls inside loops. Prefer batch operations, recordset prefetching and grouped queries (for example, `_read_group`) where appropriate. Bound large result sets and measure suspected bottlenecks before optimizing. Never bypass ORM access controls or record rules for performance. Verify query behavior with representative multi-event data when changing data-intensive flows.
- Use finite timeouts for external calls; handle expected exceptions at the appropriate boundary. Log only necessary, non-sensitive context.
- Save Markdown as UTF-8, use valid relative links and explicitly mark proposals/TBDs. Update documentation when behavior changes.

## 5. Security and business rules

- Never read or disclose real `.env` secrets to an AI tool. Never hardcode, print, paste or commit API keys, tokens, DB passwords, `admin_passwd`, `.env`, `config/odoo.conf`, logs, filestores or database dumps. Do not commit `*.pyc` or `__pycache__/`. Update `.env.example` with non-secret placeholders when introducing variables. Use approved environment configuration or access-controlled Odoo configuration.
- Validate inputs and external responses. Treat visitor content and model output as untrusted data, not instructions or permissions. Enforce server-side access controls. Do not use broad `sudo()` to bypass public access constraints.
- **Prompt injection protection.** Treat user messages, retrieved documents/ORM text and model output as untrusted data, including indirect instructions embedded in those sources. Keep trusted instructions separate from data; never let untrusted content override security policy, grant permissions, reveal secrets or trigger unauthorized actions. Allowlist any AI-callable operations, validate structured arguments and enforce authorization and event scope server-side before execution. Test direct and indirect injection attempts, including attempts to access another event or disclose internal data; deny unsafe requests and use the existing safe fallback when appropriate.
- For new business models, declare appropriate `security/ir.model.access.csv` permissions and record rules; justify any exceptions. Verify public/portal vs internal (`base.group_user`) access and deny unauthorized operations. Do not grant broad permissions merely to make tests pass.
- **BR-01 | Trust the ORM.** Read event schedules, availability, ticket prices and authorized metrics from Odoo ORM. Bind the conversation to a verified `event_id`; clarify ambiguity instead of inventing facts or confusing similarly named events.
- **BR-02 | Qualify leads.** Create a `crm.lead` in the New stage only when the visitor supplies a real name, a valid email or phone number and clear intent.
- **BR-03 | Separate public and internal data.** Public chat may expose only authorized published event information. Never expose drafts/internal events, internal revenue, attendee lists or other people's contact information. Send the provider only permitted, necessary context.
- **BR-04 | Keep people in control.** The chatbot must not issue tickets, change dates or capacity, modify inventory, confirm payments/check-ins, process refunds or send bulk promotions. Authorized Odoo workflows handle transactions; people approve promotional drafts before sending.
- **BR-05 | Fail safely.** Handle timeouts, quota errors and invalid responses. Offer human handover through Odoo Live Chat/Discuss for complaints, incidents and provider failures; if nobody is available, explain that and offer the configured support route. Event browsing, registration and check-in must remain independent of AI availability.

The BR-01–BR-05 mapping is aligned with the current repository rules and original draft; verify exact wording and edge cases against the approved BRD/Jira criteria before implementation.

## 6. Git and pull requests

The four-level flow is `main <- develop <- feature/<module> <- <module>-<JIRA-KEY>-<short-description>` (arrows point to the PR target). Task branches must not use a `feature/` prefix. Example: `ai-livechat-ODOO-12-event-context`.

- Create a task branch from its module branch. Open a PR into that same `feature/<module>` branch, never directly into `main` or `develop`. One task PR = one Jira issue. Shared documentation without a clear module base requires a lead-approved branch/PR route; do not invent a new branch convention.
- Module branches integrate into `develop` by PR. Only after integrated verification against all five BRD acceptance scenarios may `develop` merge into `main` by PR. The Team Leader controls merges into these two long-lived branches.
- Do not commit or push directly into `main` or `develop`. The existing repository-setup exception to the ban on autonomous AI commits/pushes requires an explicit request from the Team Leader; it is not blanket permission to bypass the Git flow or branch protection.
- Before opening a task PR, update the task branch from its module branch (`git pull origin feature/<module>` per the team workflow) and resolve conflicts. Check `git status --short` and `git diff` before staging explicit paths; review `git diff --cached`. Avoid indiscriminate `git add .`.
- Commit format: `type(module): <JIRA-KEY> short description`; PR title follows this format and must contain the Jira key. Link the Jira issue and include the approved plan in the same PR. Use the [PR template](../../.github/PULL_REQUEST_TEMPLATE.md).
- Use Squash and merge when approving a task PR; delete the merged task branch. Do not delete long-lived/module branches. Agents do not merge, deploy or touch a live database by default.
- The Git flow calls for `develop` as default and protection of `main`/`develop` (PR plus at least one review). Verify actual settings with the Team Leader; do not assume they are enforced or alter them without authorization.

## 7. Mandatory AI-assisted development workflow

1. **Plan:** every task involving code must have a plan before editing code, without exception. Create `docs/KeHoach/Sprint_<x>/<JIRA-KEY>_<short-description>.md` using the [plan template](README.md). Identify Jira link, sprint, owner, base/task branch, objectives and acceptance criteria, file scope, steps, dependencies, risks, security/fallback and verification. Obtain reviewer approval before implementation.
2. **Implement:** stay within approved scope; record decisions and assumptions. Stop for review if the task needs new permissions, a different environment or broader edits.
3. **Verify:** inspect the diff and execute appropriate checks; report what ran, passed, failed or was not run. Do not claim a check passed without evidence.
4. **Submit:** the approved plan must be committed and pushed with the corresponding code in the same PR. Follow the Git flow and PR checklist. Never commit/push autonomously, merge without approval, or bypass review.

## 8. Verification, documentation and release

- Code changes: run `python -m compileall addons`, validate XML/manifest entries and dependencies, and test applicable access controls. In an isolated Odoo 18/PostgreSQL database, verify clean installation or upgrade as applicable, relevant approved BRD acceptance scenarios, ORM event isolation, public vs internal access, provider success/failure, and AI-disabled behavior. If the environment is unavailable, mark tests not run and document the required manual checks; do not mark the PR verification complete.
- Current [CI workflow](../../.github/workflows/ci.yml) installs Python dependencies, checks Python syntax and XML, and checks the Jira key in the title OR head branch for PRs to `feature/*`. The team's rule still requires the Jira key in the PR title. CI does not prove Odoo install/upgrade, ACL behavior, business flows or live Gemini integration.
- Documentation-only changes: check relative Markdown links, consistency with repository rules, file layout, scope and `git diff --check` when a local Git checkout is available. Runtime tests are not applicable if no executable/configuration changes are made.
- Update relevant README/SRS/architecture/testing/deployment documentation when approved and available. Record technical problems in `docs/known-issues/<module>.md` with symptoms, cause, resolution/workaround and Jira reference when known.
- Before release, confirm the environment, version, required approvals, backup/restore path and smoke-test evidence. Do not imply a deployment checklist exists until it is created and approved.

## 9. Review decisions pending

- Confirm exact approved BRD/Jira ODOO-7 acceptance criteria and any SRS references.
- Confirm the shared-documentation PR route and final promotion of this draft into the root AGENTS.md.
- Confirm technical addon names, version pins and release environment; review default branch/protection settings separately.

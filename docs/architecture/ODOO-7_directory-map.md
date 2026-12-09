# CD-PY | Repository and Odoo architecture directory map

**Issue:** ODOO-7 · **Revision:** V3 · **Status:** architecture proposal for team review.  
**Scope:** directory layout, ownership, dependencies and integration boundaries for the Odoo 18 Community event/CRM chatbot project. This document is not an implementation plan or evidence of deployed functionality.

## 1. Verified repository baseline

Inspected 2026-12-08: `main`, commit [`7cabbf413b8b68b94b83bc910f047d9c825c569a`](https://github.com/CD-PY/CD-PY/commit/7cabbf413b8b68b94b83bc910f047d9c825c569a). All six branches pointed to the same commit. The complete tracked tree (before adding the two review drafts):

```text
CD-PY/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug.md
│   │   └── feature.md
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/
│       └── ci.yml
├── addons/
│   └── .gitkeep
├── config/
│   └── odoo.conf.example
├── docs/
│   ├── GIT_FLOW.md
│   ├── KeHoach/
│   │   └── README.md
│   └── known-issues/
│       └── README.md
├── .env.example
├── .gitignore
├── AGENTS.md
├── CONTRIBUTING.md
├── README.md
└── requirements.txt
```

There are no implemented custom addons yet. The committed example config files are placeholders, not production configuration. The only new tracked paths proposed by this submission are `docs/KeHoach/AGENTS-DRAFT.md` and `docs/KeHoach/DIRECTORY-MAP.md`. Preserve all existing files, particularly the active root `AGENTS.md`. Do not treat the review draft as active directory-scoped agent instructions.

## 2. Target repository layout (proposed, not implemented)

Legend: `[E]` existing in the baseline; `[R]` two files in this review; `[P]` proposed for later approved work; `[C]` conditional, only if needed. Names of future addons, the final split and sprint assignments are not yet approved.

```text
CD-PY/
├── .github/                           [E] PR / issues / CI
├── addons/                            [E] custom installable addons only
│   ├── .gitkeep                       [E] until actual addon files exist
│   ├── cdpy_core_ai/                  [P] shared AI integration
│   ├── cdpy_event_workflow/           [P] event lifecycle and gates
│   ├── cdpy_ai_livechat/              [P] event-aware visitor assistant
│   └── cdpy_crm_automation/           [P] CRM assistance and human review
├── config/
│   └── odoo.conf.example              [E] safe configuration template
├── docs/
│   ├── README.md                      [P] documentation navigation
│   ├── GIT_FLOW.md                    [E] branch and review rules
│   ├── KeHoach/
│   │   ├── README.md                  [E] plan template
│   │   ├── AGENTS-DRAFT.md             [R] review copy
│   │   ├── DIRECTORY-MAP.md           [R] this document
│   │   └── Sprint_<n>/                [P] actual approved Jira plans
│   │       └── <JIRA-KEY>_<slug>.md
│   ├── requirements/
│   │   └── SRS.md                     [P] approved requirements and criteria
│   ├── architecture/
│   │   ├── README.md                  [P] components and integration contracts
│   │   └── adr/                       [C] significant design decisions
│   ├── testing/
│   │   └── README.md                  [P] scenarios and evidence index
│   ├── deployment/
│   │   └── README.md                  [P] setup, release and recovery
│   └── known-issues/
│       ├── README.md                  [E] issue note template
│       └── <module>.md                [C] only for reproduced issues
├── .env.example                       [E] non-secret defaults
├── .gitignore                         [E] local artifacts excluded
├── AGENTS.md                          [E] active project instructions
├── CONTRIBUTING.md                    [E] contributor rules
├── README.md                          [E] entry point and local setup
└── requirements.txt                   [E] extra Python dependencies
```

Four Git workstreams do not require four addons. The four-addon layout above is a recommended starting option to support parallel ownership, dependency isolation and incremental installs; the team may approve a smaller number of addons if this better fits the delivery scope. Do not create empty package trees or duplicate Odoo core modules merely to match this picture.

## 3. Proposed addon boundaries and dependency direction

Arrows point from the consumer to its required provider. Dotted dependencies in the table are conditional, not approved manifest entries.

```mermaid
flowchart TD
    EW[cdpy_event_workflow] --> CA[cdpy_core_ai]
    LC[cdpy_ai_livechat] --> CA
    CRM[cdpy_crm_automation] --> CA
    CA --> BASE[Odoo base]
    EW --> EVENT[Odoo event / mail]
    LC --> CHAT[Odoo website_event / im_livechat / mail]
    CRM --> OCRM[Odoo crm / mail]
    CA --> API[Configured external AI provider]
```

| Proposed addon | Workstream | Candidate direct Odoo dependencies | Responsibility / boundary |
| --- | --- | --- | --- |
| `cdpy_core_ai` | `feature/core-ai` | `base` | Shared provider client, safe configuration, timeouts, error handling and fallback result contract. No event/CRM business rules. |
| `cdpy_event_workflow` | `feature/event-workflow` | `event`, `mail`, shared AI addon | Six stages, five gates G1–G5, organizer dashboard and internal assistance. Odoo models own business state. |
| `cdpy_ai_livechat` | `feature/ai-livechat` | `event`, `website_event`, `im_livechat`, `mail`, shared AI addon | Public Q&A, event/session binding, authorized ORM reads, human handover. No independent ticket/payment workflow. |
| `cdpy_crm_automation` | `feature/crm-automation` | `crm`, `mail`, shared AI addon | Qualify and create leads, sentiment assistance, human-reviewed promotional drafts. Owns CRM write authorization. |

Manifest `depends` must describe actual imports, model inheritance, XML references and assets. Confirm dependency names against the installed Odoo 18 Community version. If CRM consumes custom Live Chat records, decide on a one-way CRM-to-Live-Chat dependency or a small explicit integration addon; if Live Chat reads custom gate fields, add a one-way Live-Chat-to-Event-Workflow dependency. Do not create circular dependencies or let `core_ai` import higher-level addons. Prefer existing Odoo models/interfaces where possible. Installation order: shared AI first, then independent consumers in dependency order; integration tests cover installed combinations.

## 4. Standard installable-addon structure

Reference layout derived from Odoo 18 module conventions; create conditional directories only when an approved feature needs them. Python package directories must have the relevant `__init__.py` imports. Example filenames are suggestions, not promised models or API contracts.

```text
addons/<technical_addon_name>/
├── __init__.py                       # Python package entry point
├── __manifest__.py                   # metadata, depends, data, assets, installability
├── models/                           # ORM extensions and business invariants
│   ├── __init__.py
│   └── <model>.py
├── security/                         # if new models / permissions require it
│   ├── <module>_security.xml          # groups and record rules as needed
│   └── ir.model.access.csv             # model access matrix
├── views/                            # inherited UI, menus, QWeb templates
│   └── <model>_views.xml
├── data/                             # configuration records, templates, cron if needed
│   └── <purpose>_data.xml
├── controllers/                      # only for required HTTP endpoints
│   ├── __init__.py
│   └── <route_group>.py
├── services/                         # optional project convention for focused helpers
│   ├── __init__.py
│   └── <service>.py
├── wizard/                           # optional transient model workflows
├── static/
│   ├── src/                          # JS / XML / SCSS only as required
│   └── tests/                        # frontend tests if UI assets are added
├── i18n/                             # translations as needed
├── demo/                             # synthetic demonstration records only
└── tests/
    ├── __init__.py                   # imports test modules for discovery
    └── test_<behavior>.py
```

Declare XML/CSV data in the manifest in dependency order (e.g., groups before access/rules referencing those groups). Declare asset bundles in the manifest only when required. Do not add a custom HTTP endpoint, wizard, background job, or frontend bundle if native Odoo extension mechanisms suffice. `services/` is a project convention, not a mandatory Odoo directory. Pure helper functions need no ORM registration; business transactions and access decisions belong in Odoo model methods. Test imports belong in `tests/__init__.py`, not normal runtime imports.

## 5. Feature-level file placement (illustrative)

The following names illustrate a minimal set of responsibilities. Final filenames, model names and field names belong to approved Jira plans; prefer native Odoo model extensions over new parallel business entities.

```text
addons/
├── cdpy_core_ai/
│   ├── __init__.py / __manifest__.py
│   ├── models/res_config_settings.py     # only if settings UI is needed
│   ├── services/ai_client.py             # provider transport, timeout, error normalization
│   ├── services/ai_provider.py           # adapter boundary if multiple providers are needed
│   ├── views/res_config_settings_views.xml  # optional safe settings UI
│   └── tests/test_ai_client.py           # mocked provider success/failure
├── cdpy_event_workflow/
│   ├── __init__.py / __manifest__.py
│   ├── models/event_event.py             # extend event state and gate enforcement
│   ├── models/event_gate.py              # only if a separate gate model is justified
│   ├── security/                        # event/gate ACL and record rules as required
│   ├── views/event_event_views.xml       # organizer UI / multi-event views
│   └── tests/test_event_workflow.py      # gate checks, authorization, event isolation
├── cdpy_ai_livechat/
│   ├── __init__.py / __manifest__.py
│   ├── models/                          # extend relevant native session/chat models
│   ├── services/event_context.py         # permission-filtered event context assembly
│   ├── services/chat_response.py         # request orchestration and safe fallback
│   ├── controllers/                      # conditional; reuse native routes when possible
│   ├── views/                            # inherited templates if necessary
│   ├── static/src/                       # conditional chat UI assets
│   └── tests/test_event_chat.py          # published scope, injection, handover, AI-off
└── cdpy_crm_automation/
    ├── __init__.py / __manifest__.py
    ├── models/crm_lead.py                # native lead extension / validation
    ├── services/lead_qualification.py    # validate identity, contact and clear intent
    ├── services/marketing_draft.py       # draft-only assistance, no auto-send
    ├── security/                         # CRM-specific permissions if needed
    ├── views/crm_lead_views.xml          # optional review UI
    └── tests/test_crm_automation.py      # qualification, permissions, draft approval
```

Each actual `models/`, `services/`, `controllers/` or other imported Python package needs its appropriate `__init__.py`; tests need their own import file. Files are added as the corresponding work is approved, not all at once. Sentiment analysis and organizer Chatter assistance should use the shared client and stay within their owning workstreams. Any scheduler, new field, model or integration interface must be justified in the task plan.

## 6. Runtime boundaries and data flow

```mermaid
flowchart TD
    UI[Visitor / organizer / CRM UI] --> ENTRY[Native Odoo entry point or approved controller]
    ENTRY --> AUTH[Validate identity, role, input and event scope]
    AUTH --> ORM[Authorized Odoo ORM reads / business rules]
    ORM --> CTX[Minimum permitted context]
    CTX --> CORE[Shared AI adapter]
    CORE --> PROVIDER[Configured AI provider]
    PROVIDER --> CHECK[Validate output / deny unsafe actions]
    CHECK --> RESULT[Answer or proposed draft]
    CHECK --> FALLBACK[Human handover or configured support]
    RESULT --> HUMAN[Authorized human review when required]
    HUMAN --> ORM
```

- Odoo is the system of record for event, registration, check-in and CRM transactions. AI output is untrusted; never treat it as authority or a direct SQL/ORM command. No arbitrary model/method dispatch, cross-event access or bypass of record rules. Prompt injection protections and ORM batch-query rules in the companion draft apply throughout.
- Public context contains only permitted published event data. Organizer and CRM context requires role-specific authorization. Send the AI provider only the minimum permitted context, with no credentials, raw internal records or unnecessary personal data. Verify event scope both when reading and before any allowed operation.
- Keep provider transport independent of business actions. Fail safely on quota, timeout, malformed output or disabled AI; native Odoo registration and check-in continue. Human review governs promotional sending, refunds, ticketing and payment-related actions.
- Qualification for CRM uses validated name, valid email or phone and clear intent (BR-02). A denied or incomplete request must not create a lead. Confirm deduplication/consent and exact BRD edge cases with the team rather than silently inventing requirements.

## 7. Verification placement and ownership

| What to verify | Where evidence/code belongs |
| --- | --- |
| Python/XML and Jira-key CI checks | Existing [CI workflow](../../.github/workflows/ci.yml); update only via approved CI task |
| Provider success, failure, timeout, malformed output | Core addon `tests/`, mock provider; no real keys or required external requests |
| Gate enforcement, event isolation, roles | Event addon tests; synthetic multi-event records |
| Public/internal separation, prompt injection, handover | Live Chat addon tests; include direct/indirect injection and AI-disabled case |
| Qualified lead, draft-only marketing, unauthorized writes | CRM addon tests; validate positive and negative cases |
| Install/upgrade, integrated dependencies, five BRD scenarios | Isolated Odoo test database; planned evidence in `docs/testing/` and Jira/PR |

Use Odoo test discovery and test tags appropriate to the scenario. Current CI only checks syntax, XML and PR Jira key, not real Odoo installation or full acceptance. Record exact commands, results, not-run checks and version/environment in the relevant plan/PR. Do not commit test DB dumps, real visitor transcripts or production credentials.

## 8. Local runtime and tracked-file boundary

| Tracked / reviewable | Local / excluded from Git |
| --- | --- |
| `addons/` custom source and synthetic test/demo data | Odoo core checkout outside project; local database and filestore |
| `.env.example`, `config/odoo.conf.example` | `.env`, `config/odoo.conf`, secrets and actual credentials |
| `requirements.txt` supplemental Python packages | `.venv/`, `__pycache__/`, `*.pyc`, local logs |
| Markdown requirements, architecture and test evidence without PII | Raw conversations, production exports, local backups and private evidence |

Use the root setup guide and actual Odoo core/custom addons paths for local runtime. Containers, infrastructure and release automation are not approved by this map; do not add them just for completeness. Check `.gitignore` coverage before creating any new local artifact.

## 9. Git workstreams and PR routing

All four feature branches currently exist. The arrows below indicate the PR target, not automatic deployment or an addon dependency.

```mermaid
flowchart LR
    T1[core-ai-ODOO-xx-slug] --> F1[feature/core-ai]
    T2[event-workflow-ODOO-xx-slug] --> F2[feature/event-workflow]
    T3[ai-livechat-ODOO-xx-slug] --> F3[feature/ai-livechat]
    T4[crm-automation-ODOO-xx-slug] --> F4[feature/crm-automation]
    F1 --> DEV[develop]
    F2 --> DEV
    F3 --> DEV
    F4 --> DEV
    DEV --> MAIN[main]
```

Each task branch has one Jira issue and one reviewed plan, submitted with its changes to its module branch. The Team Leader owns merges to long-lived branches. Follow [Git flow](../GIT_FLOW.md) and [contribution rules](../../CONTRIBUTING.md), including squash merge and deletion of completed task branches. Shared documentation tasks without a module base require a lead-approved PR route. No direct commits to `main` or `develop` under the documented workflow. At inspection, GitHub reported `main` as default and `protected=false` for all branches; intended settings are `develop` default and protection of `main` and `develop`. Settings/rulesets must be verified and changed separately by an authorized maintainer.

## 10. Reference index and pending decisions

| Existing resource | Purpose |
| --- | --- |
| [Root README](../../README.md) | Project setup and scope |
| [Root AGENTS.md](../../AGENTS.md) | Active rules; unchanged by these review drafts |
| [AGENTS-DRAFT.md](AGENTS-DRAFT.md) | Companion proposed rules; included in this two-file submission |
| [CONTRIBUTING.md](../../CONTRIBUTING.md) | Contributor rules |
| [Git flow](../GIT_FLOW.md) | Branch/PR policy |
| [Plan template](README.md) | Jira plan format |
| [Known issues](../known-issues/README.md) | Technical issue records |
| [PR template](../../.github/PULL_REQUEST_TEMPLATE.md) | Review checklist |
| [CI workflow](../../.github/workflows/ci.yml) | Current automated checks |
| [Environment example](../../.env.example) / [Odoo config example](../../config/odoo.conf.example) | Safe configuration placeholders |
| [requirements.txt](../../requirements.txt) | Supplemental Python dependencies |

Odoo 18 official references: [coding guidelines](https://www.odoo.com/documentation/18.0/contributing/development/coding_guidelines.html), [module manifests](https://www.odoo.com/documentation/18.0/developer/reference/backend/module.html), [security](https://www.odoo.com/documentation/18.0/developer/reference/backend/security.html), [unit tests](https://www.odoo.com/documentation/18.0/developer/tutorials/unit_tests.html). These inform conventions, not project-specific acceptance approval.

Before implementing, confirm (1) addon count and technical names, (2) dependency and integration contracts, (3) exact approved BRD/SRS and ODOO-7 acceptance criteria, (4) sprint/plan ownership and shared-documentation PR route, and (5) runtime/version pins. No code, branch settings or root agent instructions are changed by this map.

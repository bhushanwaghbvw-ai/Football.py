# Product Requirements Document: Football Match Scoreboard

## 1. Product summary

Build a Python-based web application for organizing and following football matches taking place on multiple grounds at the same time. Administrators manage grounds, matches, and accounts; assigned referees record match events and scores; viewers follow live and completed matches from a shared dashboard.

## 2. Problem and goals

### Problem

When matches run concurrently on different grounds, organizers and viewers need one reliable place to see schedules and current scores. Referees need a straightforward way to update match records from the ground, while administrators need to control who can make those updates.

### Goals

- Show scheduled, live, and completed matches across all configured grounds.
- Let authorized referees update the score and key match events for their assigned matches.
- Let administrators manage users, roles, grounds, teams, and match assignments.
- Make score changes visible to viewers promptly without requiring manual page refresh.
- Keep an attributable record of score and match-status changes.

### Out of scope for the initial release

- Player registration, lineups, substitutions, and player statistics.
- Payments, ticketing, chat, or social features.
- Automated match-result decisions or integrations with external league systems.
- Native iOS or Android applications.

## 3. Users and permissions

| Role | Main capabilities |
|---|---|
| Administrator | Manage accounts and roles; create and edit grounds, teams, and matches; assign referees; monitor all match states; correct records with an audit trail. |
| Referee | View assigned matches; start, update, pause, and finish those matches; record goals and other supported match events; correct an entry with a reason. |
| Viewer | Browse the dashboard and match details; filter matches; see live scores, schedules, and final results. No account is required for public viewing in the MVP. |

Access must be enforced by the server, not just by hiding interface controls. A referee may update only matches assigned to them. Only administrators may create users or change roles.

## 4. Core user journeys

### Administrator schedules a match

1. Sign in.
2. Create or select the participating teams and ground.
3. Set the scheduled date/time and assign a referee.
4. Save the match as scheduled.
5. Review the match on the multi-ground dashboard.

### Referee reports a match

1. Sign in and open an assigned match.
2. Start the match.
3. Record goals and supported events as they occur.
4. Correct an event if needed, providing a reason.
5. Finish the match and confirm the final score.

### Viewer follows concurrent matches

1. Open the dashboard.
2. See matches grouped by ground, including each match's status and score.
3. Filter by ground, status, or team.
4. Open a match for its schedule and event timeline.
5. See new score/status updates appear automatically when connected.

## 5. Product requirements

### Dashboard

- Present scheduled, live, and completed matches in a single view.
- Show ground, teams, kickoff time, status, and score for each match.
- Group or filter matches by ground and status.
- Clearly distinguish live matches from scheduled and finished matches.
- Show a useful empty state when no matches match the selected filters.
- Update live match information automatically, with a visible indication if live updates are unavailable.

### Match management

- Administrators can create and edit teams, grounds, and matches.
- Each match has two teams, one ground, a scheduled start time, an assigned referee, a status, and a score.
- Prevent conflicting active/scheduled assignments for the same ground and time unless an administrator explicitly resolves the conflict.
- Support the match lifecycle: scheduled, live, paused, and completed; cancelled matches are also supported.
- Preserve historical results and the event timeline after a match is completed.

### Referee match operations

- Referees can access only matches assigned to them.
- Referees can start, pause/resume, and finish an assigned match.
- Referees can record a goal for either participating team; the displayed score is derived from recorded goals.
- Referees can correct or remove an event only with a reason, preserving the original action in the audit history.
- Prevent invalid transitions, such as starting a completed match through the normal referee workflow.

### Accounts and security

- Provide sign-in and sign-out for administrators and referees.
- Administrators can create, deactivate, and assign roles to accounts.
- Store passwords using a secure, standard password-hashing mechanism; never store plaintext passwords.
- Protect authenticated actions against common web risks, including cross-site request forgery and unauthorized access.
- Public viewers can read public match information without gaining write access.

### Match history and audit

- Record who changed a score, event, assignment, or match status and when.
- Store the before/after values and a reason when a referee or administrator corrects a match record.
- Make match events available in chronological order on the match detail view.

## 6. Success measures

- A viewer can find a live match and its ground from the dashboard without opening multiple pages.
- A referee can record a goal on an assigned live match and see the resulting score reflected in the match and dashboard.
- Unauthorized users cannot change match data, including by calling application endpoints directly.
- Connected viewers receive live score/status changes within five seconds under normal operating conditions.
- Every score correction can be traced to an account, timestamp, and reason.

## 7. Assumptions and open decisions

- The initial product is a responsive web application, not a native mobile app.
- Public viewing is enabled by default; only administrator and referee actions require accounts.
- A match has two teams, and the score is based on recorded goals.
- Match duration, half-time rules, stoppage time, extra time, and penalties vary by competition. The MVP records a configurable match clock/status and score but does not enforce competition-specific rules.
- The product owner should confirm whether viewers should instead be restricted to signed-in users, and whether multiple competitions or seasons are needed before implementation.

## 8. Proposed implementation direction

- Frontend: Python with Django, serving the responsive browser UI from Django templates.
- API: Python with FastAPI, providing the application API, authentication and authorization checks, business operations, persistence, and WebSocket live updates. The Django UI consumes the FastAPI API and does not access the database directly.
- Data store: PostgreSQL for persistent match, account, and audit records. Use PostgreSQL in local development and production.
- Live updates: FastAPI WebSockets, with a refresh/polling fallback if a live connection is unavailable.
- Containerization: Docker. Provide container configuration for the Django UI and FastAPI API, and Docker Compose configuration for running both services with PostgreSQL locally.
- Hosting: deploy the Django UI and FastAPI API as separate Render Web Services and use Render PostgreSQL for the production database. Configure secrets and environment-specific settings through Render environment variables, not source control.
- Technical design must define the API contract, authentication/session handoff between the UI and API, allowed origins/CSRF protections, database migration ownership, and internal service configuration before implementation.
- Production deployment must use HTTPS. Configure database backups and document deployment, health-check, and recovery procedures.

### System architecture diagram

The same service boundaries are used in local development and production. Locally, Docker Compose runs the services; in production, Render hosts the two web services and PostgreSQL. Only the FastAPI API reads or writes application data in PostgreSQL.

```mermaid
flowchart LR
    Browser["Admin, referee, and viewer browsers"]

    subgraph Render["Render production"]
        Django["Django UI<br/>HTML pages and forms"]
        FastAPI["FastAPI API<br/>authentication, authorization,<br/>business logic, REST and WebSockets"]
        Postgres[("Render PostgreSQL<br/>application records and audit history")]
    end

    Browser -->|"HTTPS page requests"| Django
    Django -->|"API requests and responses"| FastAPI
    Browser <-->|"WebSocket live updates"| FastAPI
    Browser -.->|"Polling fallback"| FastAPI
    FastAPI -->|"Read/write; owns migrations"| Postgres
```

### Match operations happy path

This flow shows the primary successful journey from administrator setup through referee reporting to a viewer seeing the final result. Validation failures, access denials, and scheduling conflicts follow the error handling requirements elsewhere in this PRD.

```mermaid
flowchart TD
    Start([Start])
    AdminLogin["Administrator signs in"]
    Setup["Create or select teams and ground"]
    Schedule["Schedule match and assign referee"]
    Validate["FastAPI validates request and permissions"]
    SaveScheduled["Save scheduled match and audit record"]
    Dashboard["Django dashboard displays scheduled match"]
    Viewer["Viewer opens dashboard and connects"]
    Subscribe["Subscribe to match live updates"]
    RefLogin["Assigned referee signs in"]
    OpenAssigned["Open assigned match"]
    StartMatch["Start match"]
    ValidateStart["FastAPI validates assignment and transition"]
    SaveLive["Save live status and audit record"]
    RecordGoal["Record goal for a participating team"]
    ValidateGoal["FastAPI validates assignment and match state"]
    SaveEvent["Save goal event and audit record"]
    DeriveScore["Derive score from valid goal events"]
    BroadcastLive["Publish live score/status update over WebSocket"]
    SeeLive["Viewer sees current score and event timeline"]
    Finish["Referee finishes match"]
    ValidateFinish["FastAPI validates assignment and transition"]
    SaveFinal["Save completed status and final audit record"]
    BroadcastFinal["Publish final status and score over WebSocket"]
    SeeFinal["Viewer sees final score and preserved history"]
    End([End])

    Start --> AdminLogin --> Setup --> Schedule --> Validate
    Validate --> SaveScheduled --> Dashboard
    Dashboard --> Viewer --> Subscribe
    Dashboard --> RefLogin --> OpenAssigned --> StartMatch
    StartMatch --> ValidateStart --> SaveLive --> RecordGoal
    RecordGoal --> ValidateGoal --> SaveEvent
    SaveEvent --> DeriveScore --> BroadcastLive --> SeeLive
    Subscribe --> SeeLive
    SeeLive --> Finish --> ValidateFinish --> SaveFinal
    SaveFinal --> BroadcastFinal --> SeeFinal --> End
```

### Local development and hosting recommendation

- Recommended local development setup: Docker Compose starts the Django UI, FastAPI API, and PostgreSQL, so developers use a consistent environment without installing PostgreSQL directly on their machines.
- Open the site on the development machine using the local address and port documented in the setup instructions.
- For a demo on a trusted private network, the developer may bind the local service to the machine's LAN interface and share its private-network address. Restrict access to trusted devices; do not expose the development server or database directly to the public internet.
- Use Render for internet-accessible staging or production rather than treating a developer workstation as a production host.

## 9. Sprint-wise delivery plan

Plan for six two-week sprints. Each sprint should end with a working, reviewable increment in a test environment. Sprint scope may be adjusted after technical design, but the acceptance criteria below define the intended outcomes.

### Sprint 1 — Project foundation and technical design

**Goal:** Establish a deployable application foundation and agree on the core data model.

- Set up the Django UI and FastAPI API as separate services; agree on their API contract and configure the Render deployment target.
- Add Docker configuration for both services and Docker Compose for the UI, API, and PostgreSQL; document local startup and access.
- Configure PostgreSQL for development and test environments, assign schema migrations to the FastAPI API service, and add environment-based settings and secret handling for both services.
- Define API-owned models and migrations for accounts, roles, grounds, teams, matches, match events, and audit records.
- Add automated UI, API, and service-integration test commands, a basic CI check, and health-check endpoints.
- Create the responsive application shell and document local setup.

**Exit criteria:**

- A developer can run the application and tests using documented steps.
- Docker Compose starts the Django UI, FastAPI API, and PostgreSQL for local development.
- CI runs the test suite successfully.
- Initial migrations apply cleanly to a fresh PostgreSQL database.
- The Django UI can retrieve application data through the FastAPI API without accessing PostgreSQL directly.
- No production secrets are committed to the repository.

### Sprint 2 — Accounts, roles, and authorization

**Goal:** Secure administrative and referee workflows before adding match operations.

- Implement sign-in, sign-out, account creation, deactivation, and role assignment through FastAPI; provide Django screens for administrator account management.
- Enforce administrator, referee, and public-viewer permissions in FastAPI for every protected API operation.
- Add CSRF protection and secure password hashing using framework-supported defaults.
- Add tests for permitted and denied access, including direct requests to protected endpoints.
- Provide basic account-management screens for administrators.

**Exit criteria:**

- Administrators can create and deactivate accounts and assign roles.
- Referees cannot access administrative account actions; match-assignment authorization is verified with match operations in Sprint 4.
- Public viewers have read-only access and cannot perform write actions.
- Authentication and role-authorization tests pass for the implemented endpoints.

### Sprint 3 — Grounds, teams, and match scheduling

**Goal:** Allow administrators to create the entities and schedules needed to run matches.

- Implement FastAPI operations and Django UI workflows for creating, viewing, and editing grounds and teams.
- Implement match creation and editing through FastAPI, with Django UI workflows for teams, ground, kickoff time, assigned referee, and scheduled status.
- Validate required fields, team selection, and scheduling conflicts for the same ground.
- Provide a basic administrative match list with status and assignment details.
- Add tests for validation, conflict handling, and authorization.
- For the initial scheduler, use a per-match planning duration defaulting to 120 minutes (editable from 30 to 360) only to estimate ground overlap; it is not a competition match-clock rule. A detected overlap may be explicitly overridden by an administrator only with a recorded reason.

**Exit criteria:**

- Administrators can create a scheduled match and see it in the match list.
- Invalid or conflicting schedules are rejected or clearly surfaced for administrator resolution.
- Timezone-aware kickoff times are normalized to UTC; any conflict override is explicit and auditable.
- Match records persist across application restarts.

### Sprint 4 — Referee match operations and audit history

**Goal:** Enable authorized referees to report match progress and maintain a traceable record.

- Implement the scheduled, live, paused, completed, and cancelled lifecycle in FastAPI with valid transition rules.
- Provide Django referee controls that use FastAPI operations to start, pause/resume, and finish assigned matches.
- Record goals as match events through FastAPI and derive the displayed score from those events.
- Support event correction or removal with a required reason while retaining the original action in audit history.
- Display the match event timeline and final score.
- Add tests for lifecycle transitions, assignment checks, score derivation, and audit records.

**Exit criteria:**

- A referee can update only an assigned match and complete the match workflow.
- The displayed score matches the recorded goal events.
- Corrections include the actor, timestamp, before/after values, and reason.
- Invalid transitions and unauthorized changes are rejected.

### Sprint 5 — Viewer dashboard and live updates

**Goal:** Deliver the public experience for finding and following concurrent matches.

- Build Django dashboard and match-detail pages using data from FastAPI for scheduled, live, paused, completed, and cancelled matches, grouped or filtered by ground and status.
- Show ground, teams, kickoff time, status, and score; add filtering by team.
- Build match detail views with schedule and chronological event timeline.
- Add empty states and a visible indication when live updates are unavailable.
- Publish match score/status changes through FastAPI WebSockets to connected Django pages and implement the agreed refresh/polling fallback.
- Test that public pages remain read-only and that updates propagate to connected viewers.

**Exit criteria:**

- Viewers can find matches using the dashboard filters and open match details.
- Score and status changes appear without manual refresh for connected viewers.
- Under normal test conditions, connected viewers see updates within five seconds.
- The fallback communicates that live updates are unavailable and still refreshes match data.

### Sprint 6 — End-to-end verification and release readiness

**Goal:** Validate the complete MVP, address release blockers, and prepare production operations.

- Run end-to-end tests for administrator scheduling, referee reporting, and viewer match following.
- Verify access control, CSRF protections, input validation, and audit completeness across workflows.
- Test concurrent matches on different grounds and scheduling-conflict handling.
- Check responsive layouts, accessibility basics, error states, and database migration behavior.
- Deploy the containerized Django UI and FastAPI API as separate Render Web Services with Render PostgreSQL; configure HTTPS, environment-supplied secrets, logging, backups, and operational health checks.
- Document and exercise local development and trusted-LAN demo setup without exposing development services publicly.
- Fix release-blocking defects and prepare deployment and rollback instructions.

**Exit criteria:**

- All success measures in Section 6 are demonstrated in the release candidate.
- Automated tests and CI pass, with no known release-blocking defects.
- Production configuration does not rely on committed secrets or development-only settings.
- Render deployment, backup, health-check, and rollback procedures are documented and exercised in a test environment.

### Sprint planning notes

- Treat each sprint's exit criteria as a review gate; defer non-essential scope rather than weakening authorization, auditability, or score correctness.
- Confirm the open product decisions in Section 7 before the affected workflows are finalized.
- Re-estimate sprint scope after Sprint 1 technical design, especially UI/API integration, live-update infrastructure, and the two-service Render deployment.

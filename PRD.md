# Product Requirements Document: AQM Tournament Scoreboard

## 1. Product summary

Build a Python-based web application for AQM to organize and follow tournaments across its three branches. A tournament can include multiple sports, such as chess, tennis, football, and cricket, with branch-affiliated internal teams competing in sport-specific fixtures. Administrators manage branches, teams, tournaments, grounds, fixtures, and accounts; assigned officials record results; viewers follow concurrent activity across branches from one dashboard.

## 2. Problem and goals

### Problem

When different sports and tournaments run concurrently across AQM's branches, organizers and viewers need one reliable place to see schedules and results. Officials need a straightforward way to update fixture results, while administrators need to manage branch teams, tournament setup, and access.

### Goals

- Organize concurrent tournaments and sport competitions across AQM's three branches.
- Show scheduled, live, and completed fixtures across branches and grounds.
- Let authorized officials update sport-appropriate results for their assigned fixtures.
- Let administrators manage branches, internal teams, sports, tournaments, users, roles, grounds, and assignments.
- Make score changes visible to viewers promptly without requiring manual page refresh.
- Keep an attributable record of result, fixture-status, and tournament changes.

### Out of scope for the initial release

- Individual player registration, lineups, substitutions, and player statistics. First-release entrants are internal teams; individual-only competitors and per-player statistics remain out of scope.
- Payments, ticketing, chat, or social features.
- Automated match-result decisions or integrations with external league systems.
- Native iOS or Android applications.

## 3. Users and permissions

| Role | Main capabilities |
|---|---|
| Administrator | Manage accounts and roles; configure branches, grounds, sports, teams, tournaments, and fixtures; assign officials; monitor activity; correct records with an audit trail. |
| Official | View assigned fixtures; update fixture status and sport-appropriate results; correct an entry with a reason. The existing referee role is the initial official role. |
| Viewer | Browse tournament, competition, fixture, and branch views; filter activity; see live results, schedules, and final standings where supported. No account is required for public viewing in the MVP. |

Access must be enforced by the server, not just by hiding interface controls. An official may update only fixtures assigned to them. Administrators manage privileged accounts and role changes; public sign-up may create viewer accounts only.

## 4. Core user journeys

### Administrator sets up a tournament

1. Sign in.
2. Select one of AQM's configured branches and create or select its internal teams and grounds.
3. Create a tournament and add one or more sport competitions, such as chess, tennis, football, and cricket.
4. Schedule fixtures between participating branch teams, choose a host ground and time, and assign an official.
5. Review concurrent fixtures from all branches on the tournament dashboard.

### Official reports a fixture

1. Sign in and open an assigned fixture.
2. Start the fixture.
3. Record a result using the scoring format for its sport (for example, football goals, tennis set scores, a chess win/draw/loss, or cricket innings totals).
4. Correct a result if needed, providing a reason.
5. Finish the fixture and confirm its result.

### Viewer follows concurrent matches

1. Open the dashboard.
2. See tournaments, sports, branches, and fixtures, including each fixture's status and result.
3. Filter by tournament, sport, branch, ground, status, or team.
4. Open a fixture for its schedule and result history.
5. See new result/status updates appear automatically when connected.

## 5. Product requirements

### Dashboard

- Present concurrent tournaments and fixtures from all active branches in a single view.
- Show tournament, sport, host branch/ground, participating teams, scheduled time, status, and sport-appropriate result.
- Group or filter fixtures by tournament, sport, branch, ground, status, and team.
- Clearly distinguish live fixtures from scheduled and finished fixtures.
- Show a useful empty state when no matches match the selected filters.
- Update live match information automatically, with a visible indication if live updates are unavailable.

### Match management

- AQM is the organization boundary. Seed the three existing branches during initial setup and allow administrators to add, rename, and deactivate branches later; the actual branch names must be supplied by AQM.
- Each internal team belongs to one branch. A tournament may include teams from any active branch; team names are unique within their branch.
- An administrator can create a tournament containing one or more sport competitions. A competition selects a sport and owns its fixtures and standings/results.
- A fixture belongs to one competition, has two different participating teams, a host branch/ground, a scheduled start time, an assigned official, a status, and a result appropriate to its sport.
- Fixtures in different branches and sports may be scheduled and updated concurrently. Prevent conflicting assignments to the same physical ground and time unless an administrator explicitly resolves the conflict.
- Preserve historical results and event history after a fixture is completed.

### Sport-specific results

- Do not assume every sport is scored as football goals. The result model must identify the sport and retain a validated result in that sport's format.
- Initial sport profiles are football (goal-derived score), tennis (set-based result), chess (win/draw/loss result), and cricket (innings runs, wickets, overs, and fixture outcome). These are fixture-level representations; detailed rule enforcement, tournament tie-breaks, board/round aggregation, tennis scoring variants, and cricket formats/innings rules require product decisions before implementation.
- Keep score/result calculation isolated by sport so additional sports do not require changing the shared tournament and branch model.
- The initial release tracks internal teams as entrants. For chess, tennis, or cricket fixtures, an internal team represents the branch entry; individual participant identities, ball-by-ball records, and per-player statistics are deferred.

### Official fixture operations

- Officials can access only fixtures assigned to them.
- Officials can start, pause/resume, and finish an assigned fixture.
- Officials can record a result using the selected sport's result format; football's score is derived from recorded goals.
- Officials can correct or remove a result/event only with a reason, preserving the original action in the audit history.
- Prevent invalid transitions, such as starting a completed fixture through the normal official workflow.

### Accounts and security

- Welcome users at sign-in and provide sign-in/sign-out for administrators and referees; self-registered viewers sign in with their mobile number.
- Administrators can create, deactivate, and assign roles to accounts.
- Let new users create viewer accounts with their name, unique mobile number, and password. Public registration cannot grant administrator or referee access.
- Clearly state that mobile numbers are not SMS-verified in the current release.
- Store passwords using a secure, standard password-hashing mechanism; never store plaintext passwords.
- Protect authenticated actions against common web risks, including cross-site request forgery and unauthorized access.
- Public viewers can read public match information without gaining write access.

### Fixture history and audit

- Record who changed a result, event, assignment, fixture status, or tournament setup and when.
- Store the before/after values and a reason when a referee or administrator corrects a match record.
- Make match events available in chronological order on the match detail view.

## 6. Success measures

- A viewer can find a live fixture, its sport, branch, and ground from the dashboard without opening multiple pages.
- An assigned official can record a result in the fixture's sport format and see it reflected in the fixture and dashboard.
- Administrators can run fixtures in parallel across all three AQM branches without confusing branch teams or tournament results.
- Unauthorized users cannot change branch, tournament, fixture, or result data, including by calling application endpoints directly.
- A new user can register a viewer account using a name, unique mobile number, and password; the account can sign in with that mobile number and cannot self-assign a privileged role.
- Connected viewers receive live result/status changes within five seconds under normal operating conditions.
- Every score correction can be traced to an account, timestamp, and reason.

## 7. Assumptions and open decisions

- The initial product is a responsive web application, not a native mobile app.
- Public viewing is enabled by default; only administrator and referee actions require accounts.
- A tournament is the umbrella event; it contains one or more sport-specific competitions, each of which contains fixtures between internal teams.
- The first deployment is configured with AQM's current three branches; branch names and initial team lists must be provided during setup. The branch model remains extensible.
- Fixtures are team-versus-team in the MVP. Individual competitors, doubles/team line-ups, and per-player results are not tracked.
- Sport results use football goals, tennis sets, chess win/draw/loss, or cricket innings totals at fixture level initially. Exact tennis formats, chess team/board aggregation, cricket formats and innings rules, and tournament standings/tie-break rules must be confirmed before finalizing scoring behavior.
- Match durations and sport rules vary. Scheduling duration is separate from sport-specific play rules.
- The product owner should confirm whether viewers should instead be restricted to signed-in users and the desired tournament formats before implementation.

## 8. Proposed implementation direction

- Frontend: Python with Django, serving the responsive browser UI from Django templates.
- API: Python with FastAPI, providing the application API, authentication and authorization checks, business operations, persistence, and WebSocket live updates. The Django UI consumes the FastAPI API and does not access the database directly.
- Data store: PostgreSQL for persistent organization, branch, team, tournament, competition, fixture, result, account, and audit records. Use PostgreSQL in local development and production.
- Live updates: FastAPI WebSockets, with a refresh/polling fallback if a live connection is unavailable.
- Containerization: Docker. Provide container configuration for the Django UI and FastAPI API, and Docker Compose configuration for running both services with PostgreSQL locally.
- Hosting: deploy the Django UI and FastAPI API as separate Render Web Services and use Render PostgreSQL for the production database. Configure secrets and environment-specific settings through Render environment variables, not source control.
- Technical design must define the API contract, authentication/session handoff between the UI and API, allowed origins/CSRF protections, database migration ownership, and internal service configuration before implementation.
- Production deployment must use HTTPS. Configure database backups and document deployment, health-check, and recovery procedures.

### System architecture diagram

The same service boundaries are used in local development and production. Locally, Docker Compose runs the services; in production, Render hosts the two web services and PostgreSQL. Only the FastAPI API reads or writes application data in PostgreSQL.

```mermaid
flowchart LR
    Browser["AQM admin, official, and viewer browsers"]

    subgraph Render["Render production"]
        Django["Django UI<br/>HTML pages and forms"]
        FastAPI["FastAPI API<br/>authentication, authorization,<br/>business logic, REST and WebSockets"]
        Postgres[("Render PostgreSQL<br/>branches, teams, tournaments,<br/>fixtures, results and audit history")]
    end

    Browser -->|"HTTPS page requests"| Django
    Django -->|"API requests and responses"| FastAPI
    Browser <-->|"WebSocket live updates"| FastAPI
    Browser -.->|"Polling fallback"| FastAPI
    FastAPI -->|"Read/write; owns migrations"| Postgres
```

### Tournament domain model

This model separates AQM branch ownership from tournament participation: a team belongs to one branch but may enter competitions hosted by another branch. Each fixture uses the result profile selected by its sport.

```mermaid
flowchart LR
    AQM["AQM organization"] --> Branch["Branch"]
    Branch --> Team["Internal team"]
    Branch --> Ground["Ground"]
    AQM --> Tournament["Tournament / event"]
    Tournament --> Competition["Sport competition"]
    Competition --> Sport["Sport profile<br/>chess, tennis, football, cricket"]
    Competition --> Fixture["Fixture"]
    Competition --> Entry["Eligible team entry"]
    Team --> Entry
    Fixture --> Home["Home entry"]
    Fixture --> Away["Away entry"]
    Home --> Entry
    Away --> Entry
    Fixture --> Ground
    Fixture --> Official["Assigned official"]
    Fixture --> Result["Sport-specific result"]
    Fixture --> Audit["Audit history"]
```

### Tournament and fixture happy path

This flow shows the primary successful journey from administrator setup through referee reporting to a viewer seeing the final result. Validation failures, access denials, and scheduling conflicts follow the error handling requirements elsewhere in this PRD.

```mermaid
flowchart TD
    Start([Start])
    AdminLogin["Administrator signs in"]
    Setup["Configure AQM branches, grounds and internal teams"]
    Tournament["Create tournament and sport competitions"]
    Schedule["Schedule branch-team fixtures and assign officials"]
    Validate["FastAPI validates request and permissions"]
    SaveScheduled["Save scheduled fixtures and audit records"]
    Dashboard["Dashboard displays parallel branch and sport fixtures"]
    Viewer["Viewer opens dashboard and connects"]
    Subscribe["Subscribe to fixture live updates"]
    RefLogin["Assigned referee signs in"]
    OpenAssigned["Open assigned fixture"]
    StartMatch["Start fixture"]
    ValidateStart["FastAPI validates assignment and transition"]
    SaveLive["Save live status and audit record"]
    RecordResult["Record sport-specific result"]
    ValidateResult["FastAPI validates assignment, sport format and fixture state"]
    SaveEvent["Save result/event and audit record"]
    DeriveScore["Calculate result using the competition's sport profile"]
    BroadcastLive["Publish live result/status update over WebSocket"]
    SeeLive["Viewer sees current result and fixture history"]
    Finish["Official finishes fixture"]
    ValidateFinish["FastAPI validates assignment and transition"]
    SaveFinal["Save completed result and audit record"]
    BroadcastFinal["Publish final status and result over WebSocket"]
    SeeFinal["Viewer sees final result and preserved history"]
    End([End])

    Start --> AdminLogin --> Setup --> Tournament --> Schedule --> Validate
    Validate --> SaveScheduled --> Dashboard
    Dashboard --> Viewer --> Subscribe
    Dashboard --> RefLogin --> OpenAssigned --> StartMatch
    StartMatch --> ValidateStart --> SaveLive --> RecordResult
    RecordResult --> ValidateResult --> SaveEvent
    SaveEvent --> DeriveScore --> BroadcastLive --> SeeLive
    Subscribe --> SeeLive
    SeeLive --> Finish --> ValidateFinish --> SaveFinal
    SaveFinal --> BroadcastFinal --> SeeFinal --> End
```

### Local development and hosting recommendation

- Recommended local development setup: Docker Compose starts the Django UI, FastAPI API, and PostgreSQL, so developers can test parallel branch tournaments without installing PostgreSQL directly on their machines.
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

**Scope note:** This completed increment is the football-only baseline. Its ground/team records are not yet branch- or tournament-scoped; complete the Sprint 5 domain-expansion tasks before claiming the updated requirements are implemented.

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

**Scope note:** This completed increment supports football goal events only. Sprint 5 adds tournament and sport-specific result models; do not treat the current goal form as a universal score editor.

- Implement the scheduled, live, paused, completed, and cancelled lifecycle in FastAPI with valid transition rules.
- Provide Django referee controls that use FastAPI operations to start, pause/resume, and finish assigned fixtures.
- Record goals as match events through FastAPI and derive the displayed score from those events.
- Support event correction or removal with a required reason while retaining the original action in audit history.
- Display the match event timeline and final score.
- Add tests for lifecycle transitions, assignment checks, score derivation, and audit records.

**Exit criteria:**

- A referee can update only an assigned fixture and complete the match workflow.
- The displayed score matches the recorded goal events.
- Corrections include the actor, timestamp, before/after values, and reason.
- Invalid transitions and unauthorized changes are rejected.

### Sprint 5 — Multi-sport tournament model, viewer dashboard, and live updates

**Goal:** Extend the football baseline to AQM's multi-branch, multi-sport tournament model and deliver the public experience for following concurrent fixtures.

- Add the AQM organization/branch model, seed the initial three branches, and scope internal teams and grounds to branches.
- Add tournaments, sport competitions, and fixtures so one event can include chess, tennis, football, cricket, and later sports across multiple branches.
- Add sport-aware result handling for football goals, tennis set results, chess win/draw/loss, and cricket innings totals; resolve detailed rules and tournament formats before implementation.
- Add the necessary API and Django setup/forms for branches, tournament competitions, and fixtures, and migrate existing football records without losing audit history.
- Build Django dashboard and fixture-detail pages using data from FastAPI for scheduled, live, paused, completed, and cancelled fixtures, grouped or filtered by tournament, sport, branch, ground, and status.
- Show ground, branch, tournament, sport, teams, kickoff time, status, and the appropriate result; add team search.
- Build fixture detail views with schedule, result and chronological event history.
- Add empty states and a visible indication when live updates are unavailable.
- Publish sport-specific result/status changes through FastAPI WebSockets to connected Django pages and implement the agreed refresh/polling fallback.
- Test that parallel fixtures across all three branches and multiple sports remain distinct, public pages remain read-only, and updates propagate to connected viewers.

**Exit criteria:**

- Viewers can find fixtures by tournament, sport, branch, ground, and team and open fixture details.
- Score and status changes appear without manual refresh for connected viewers.
- Under normal test conditions, connected viewers see updates within five seconds.
- The fallback communicates that live updates are unavailable and still refreshes fixture data.

### Sprint 6 — End-to-end verification and release readiness

**Goal:** Validate the complete MVP, address release blockers, and prepare production operations.

- Run end-to-end tests for administrator scheduling, referee reporting, and viewer match following.
- Verify access control, CSRF protections, input validation, and audit completeness across workflows.
- Test concurrent tournaments and fixtures across branches, sport-specific results, and same-ground scheduling-conflict handling.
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
- Treat the football implementation completed in Sprints 1-4 as the initial vertical slice, not evidence that multi-branch or multi-sport support is already implemented. Complete the new domain and result-model work before the Sprint 5 dashboard.
- Re-estimate sprint scope after Sprint 1 technical design, especially UI/API integration, live-update infrastructure, and the two-service Render deployment.

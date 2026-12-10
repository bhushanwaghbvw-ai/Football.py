AQM TOURNAMENT SCOREBOARD - IMPLEMENTATION TASKS
Source: requirements.text, Version 1.2
Status: Sprints 1-4 football baseline implemented and locally verified; T-025 branch foundation is in progress. Initial branch seeding and legacy-record mapping remain pending confirmation of D-008 and D-009.

TASK FORMAT
[ ] Not started  [~] In progress  [x] Done
Complete dependencies before starting a task.

PHASE 1 - PROJECT FOUNDATION

T-001 [x] Initialize the Python web project
Description: Create separate Django UI and FastAPI API services with a documented API boundary and a Docker Compose local development entry point.
Depends on: None
Acceptance: Both services start locally through Docker Compose and the Django UI can reach the FastAPI API.

T-002 [x] Configure environment-based settings
Description: Add environment-based configuration for both services, including secrets, database connection, allowed hosts/origins, and debug mode. Do not commit credentials.
Depends on: T-001
Acceptance: Both services use development settings without embedding production secrets in source control.

T-003 [x] Configure database and schema migrations
Description: Configure PostgreSQL for production and local development; define the API service as the owner of persistence and schema migrations.
Depends on: T-002
Acceptance: The API service can apply migrations to a clean PostgreSQL database and the Django UI reads application data through the API.

T-004 [x] Set up automated test framework and baseline checks
Description: Add project-standard tests for the Django UI, FastAPI routes and services, and UI/API integration.
Depends on: T-001
Acceptance: UI, API, and integration tests run with one documented command.

PHASE 2 - DOMAIN AND ACCESS CONTROL

T-005 [x] Implement user roles and account administration
Description: Implement account and role operations in FastAPI; provide Django UI screens for administrators to create, deactivate, and assign roles.
Depends on: T-001, T-003
Acceptance: Deactivated users cannot authenticate; API-side authorization restricts role assignment to administrators.

T-029 [x] Adding public viewer sign-up
Description: Add a public Django sign-up form and FastAPI registration endpoint for a name, unique mobile number, and password. Create viewer accounts only, support mobile-number sign-in, and persist user profile fields through an Alembic migration.
Depends on: T-005
Acceptance: A new user can register and sign in with their mobile number; duplicate numbers are rejected; public registration cannot assign privileged roles; the UI states that mobile numbers are not SMS-verified.

T-006 [x] Implement ground and team management
Description: Add ground and team operations through FastAPI, including uniqueness validation and active/deactivated states, with Django administrator views consuming the API.
Depends on: T-003, T-005
Acceptance: Administrators can create and maintain grounds and teams.

T-007 [x] Implement match and event data models
Description: Implement API-owned PostgreSQL persistence for matches, statuses, goal events, timestamps, referee assignments, and audit records. Derive scores from valid goal events.
Depends on: T-003, T-005, T-006
Acceptance: Migrations succeed; match scores remain consistent with event records.

T-008 [x] Implement role and match-assignment authorization
Description: Enforce permissions in FastAPI for every protected operation. Restrict referees to currently assigned fixtures and prevent viewers from writing; ensure the Django UI cannot bypass API authorization.
Depends on: T-005, T-007
Acceptance: Tests prove unauthorized direct requests cannot change fixture data.

T-009 [x] Implement audit history
Description: Record actor, timestamp, operation, and before/after values for match changes. Require a reason for event corrections or removals.
Depends on: T-007, T-008
Acceptance: Each correction is traceable and preserves the original event/action.

PHASE 3 - MATCH OPERATIONS

T-010 [x] Implement administrator match scheduling
Description: Provide FastAPI scheduling operations and Django UI for creating/editing matches with two different teams, ground, timezone-aware scheduled time, and referee assignment.
Depends on: T-006, T-007, T-008
Acceptance: Administrators can schedule a match with all required fields.

T-011 [x] Add ground scheduling conflict validation
Description: Detect overlapping matches at the same ground and require an administrator to resolve or explicitly confirm the conflict.
Depends on: T-010
Acceptance: Conflicts cannot be silently saved.

T-012 [x] Implement match lifecycle rules
Description: Support scheduled, live, paused, completed, and cancelled states; validate allowed state transitions and record status changes.
Depends on: T-007, T-009
Acceptance: Invalid transitions are rejected and valid transitions are auditable.

T-013 [x] Implement referee match controls
Description: Provide Django referee controls that use FastAPI operations to start, pause/resume, and finish assigned matches and record goals for either participating team.
Depends on: T-008, T-009, T-012
Acceptance: Only the assigned referee or administrator can perform authorized match updates.

T-014 [x] Implement event correction workflow
Description: Let authorized referees and administrators correct or remove match events with a required reason.
Depends on: T-009, T-013
Acceptance: A correction updates the derived score where applicable and retains a traceable history.

DOMAIN EXPANSION - AQM BRANCHES AND MULTI-SPORT TOURNAMENTS

T-025 [~] Adding AQM branches and branch-scoped teams/grounds
Description: Model AQM as the organization, configure its three current branches, allow future branch administration, and associate teams and grounds with their owning branch. Use branch-scoped team-name uniqueness.
Depends on: T-003, T-005, T-006
Acceptance: Three configured branches can operate independently; administrators can add/rename branches, create branch-owned teams/grounds, and schedule teams from different branches against each other.

T-026 [ ] Modeling tournaments and sport competitions
Description: Add tournament/event and sport-competition records so one tournament can contain separate chess, tennis, football, cricket, and later sport competitions, each with its own participating teams and fixtures.
Depends on: T-025, T-007
Acceptance: A tournament can contain multiple sports and fixtures without mixing their teams or schedules.

T-027 [ ] Adding sport-specific fixture result formats
Description: Replace the assumption that all fixtures score as football goals with validated sport profiles for football goal totals, tennis set results, chess win/draw/loss results, and cricket innings totals (runs, wickets, overs, and fixture outcome). Keep detailed chess aggregation, tennis variants, cricket formats/innings rules, standings, and tie-break rules subject to product decisions.
Depends on: T-026, T-007, T-009
Acceptance: Each fixture result is validated and displayed according to its competition sport; football event-derived scoring remains correct.

T-028 [ ] Migrating the football baseline to tournament fixtures
Description: Update API contracts, Django forms and views, authorization, scheduling, and audit records to use branch, tournament, sport competition, and fixture context. Preserve existing football match, event, and audit data in the schema migration.
Depends on: T-025, T-026, T-027, T-010, T-011, T-013, T-014
Acceptance: Existing football workflows continue through the generalized model, and concurrent fixtures across branches/sports remain isolated and auditable.

PHASE 4 - VIEWER DASHBOARD

T-015 [ ] Building the multi-branch tournament dashboard
Description: Build the Django dashboard using tournament and fixture data retrieved from FastAPI; show scheduled, live, paused, completed, and cancelled fixtures with tournament, sport, branch, ground, teams, scheduled time, and sport-specific result.
Depends on: T-025, T-026, T-027, T-028
Acceptance: Fixtures from all AQM branches and sports appear together with clear context and statuses.

T-016 [ ] Adding tournament, sport, branch, and team filters
Description: Support combined filtering by tournament, sport, branch, ground, and status and searching by team name.
Depends on: T-015
Acceptance: Filters can be combined and an informative empty state is shown when there are no results.

T-017 [ ] Building fixture detail and result history
Description: Build Django fixture-detail pages using FastAPI data for tournament, sport, teams, branch, ground, schedule, status, sport-specific result, and chronological events.
Depends on: T-007, T-015, T-027
Acceptance: Viewers can open a fixture and inspect its sport-appropriate result and history.

T-018 [ ] Adding live result and status updates
Description: Deliver sport-specific result and fixture-status updates from FastAPI WebSockets to connected Django dashboard and fixture-detail viewers without manual refresh; provide polling fallback and connection-state feedback.
Depends on: T-015, T-017, T-027
Acceptance: Under normal conditions, connected viewers see updates within five seconds; fallback behavior is clear when live connection is unavailable.

T-019 [ ] Make viewer and referee screens responsive and accessible
Description: Support desktop and mobile-sized browsers, keyboard operation, readable status labels, and status cues that do not rely on color alone.
Depends on: T-013, T-015, T-017, T-025, T-027
Acceptance: Core dashboard and match controls are usable on smaller screens and with a keyboard.

PHASE 5 - SECURITY, QUALITY, AND RELEASE

T-020 [ ] Apply web security protections
Description: Verify secure password hashing, HTTPS production settings, Django UI CSRF/session protections, secure UI-to-API authentication, server-side validation, allowed-origin policy, and FastAPI role-based endpoint protection.
Depends on: T-002, T-005, T-008, T-025, T-028
Acceptance: Security-related tests pass and production configuration uses secure defaults.

T-021 [ ] Add core behavior and authorization tests
Description: Test API roles and authorization, branch/team boundaries, tournament and sport isolation, fixture lifecycle, sport-specific result/event consistency, correction audit history, schedule conflicts, Django dashboard behavior, and UI/API integration.
Depends on: T-004, T-008, T-011, T-014, T-016, T-025, T-026, T-027, T-028
Acceptance: Automated tests cover the MVP acceptance criteria in requirements.text.

T-022 [ ] Verify live update and performance targets
Description: Measure dashboard and fixture-detail response times and live update delivery for concurrent activity across the three AQM branches using an agreed event-day load profile.
Depends on: T-018, T-021
Acceptance: Validate the stated three-second page-load and five-second live-update targets or document measured limitations.

T-023 [ ] Configure deployment, monitoring, and backups
Description: Prepare separate containerized Render Web Services for Django UI and FastAPI API, Render PostgreSQL, operational monitoring, and database backup/restore procedures.
Depends on: T-002, T-003, T-020, T-025, T-026, T-027, T-028
Acceptance: Deployment and recovery steps are documented and a restore is verified.

T-024 [ ] Complete MVP acceptance review
Description: Run the acceptance scenarios AC-001 through AC-012 from requirements.text with administrator, official, and viewer accounts.
Depends on: T-011, T-014, T-016, T-018, T-019, T-021, T-022, T-023, T-025, T-026, T-027, T-028
Acceptance: All acceptance scenarios pass or have explicit release-blocking issues recorded.

OPEN DECISIONS - CONFIRM BEFORE FINALIZING PRODUCT SCOPE

D-001 Viewer access: public or sign-in required?
D-002 Which tournament formats and seasons are required at launch (round robin, knockout, groups, or other)?
D-003 Sport-result rules: which tennis set/tiebreak rules and chess team/board aggregation should be supported?
D-004 Should individual chess players and tennis singles/doubles entrants be supported in a later release?
D-005 Can administrators override a ground conflict, and must a reason be recorded? Current implementation assumes yes, requires a reason, and records the override; confirm this policy before production.
D-006 Privileged account login identifier: administrator/referee accounts continue to use assigned usernames; self-registered viewers use their normalized mobile number.
D-007 Expected peak concurrent grounds, matches, referees, and viewers?
D-008 What are the names of AQM's three initial branches, and should users/officials be branch-scoped?
D-009 How should existing football teams, grounds, matches, and audit history be mapped to branches during migration?

END OF TASK LIST

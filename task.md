FOOTBALL MATCH SCOREBOARD - IMPLEMENTATION TASKS
Source: requirements.text, Version 1.0
Status: Sprints 1-3 implemented and locally verified; Sprint 4 referee operations and match-specific authorization remain in progress.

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

T-006 [x] Implement ground and team management
Description: Add ground and team operations through FastAPI, including uniqueness validation and active/deactivated states, with Django administrator views consuming the API.
Depends on: T-003, T-005
Acceptance: Administrators can create and maintain grounds and teams.

T-007 [x] Implement match and event data models
Description: Implement API-owned PostgreSQL persistence for matches, statuses, goal events, timestamps, referee assignments, and audit records. Derive scores from valid goal events.
Depends on: T-003, T-005, T-006
Acceptance: Migrations succeed; match scores remain consistent with event records.

T-008 [~] Implement role and match-assignment authorization
Description: Enforce permissions in FastAPI for every protected operation. Restrict referees to currently assigned matches and prevent viewers from writing; ensure the Django UI cannot bypass API authorization.
Depends on: T-005, T-007
Acceptance: Tests prove unauthorized direct requests cannot change match data.
Progress: Role checks are enforced and tested on the account API. Match-assignment checks remain open until match data and match operations are implemented under T-007 and T-013.

T-009 [ ] Implement audit history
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

T-012 [ ] Implement match lifecycle rules
Description: Support scheduled, live, paused, completed, and cancelled states; validate allowed state transitions and record status changes.
Depends on: T-007, T-009
Acceptance: Invalid transitions are rejected and valid transitions are auditable.

T-013 [ ] Implement referee match controls
Description: Provide Django referee controls that use FastAPI operations to start, pause/resume, and finish assigned matches and record goals for either participating team.
Depends on: T-008, T-009, T-012
Acceptance: Only the assigned referee or administrator can perform authorized match updates.

T-014 [ ] Implement event correction workflow
Description: Let authorized referees and administrators correct or remove match events with a required reason.
Depends on: T-009, T-013
Acceptance: A correction updates the derived score where applicable and retains a traceable history.

PHASE 4 - VIEWER DASHBOARD

T-015 [ ] Build the multi-ground dashboard
Description: Build the Django dashboard using match data retrieved from FastAPI; show scheduled, live, paused, completed, and cancelled matches with ground, teams, scheduled time, status, and score.
Depends on: T-007, T-010
Acceptance: Matches from multiple grounds appear in a single view with clear statuses.

T-016 [ ] Add dashboard filters and team search
Description: Support combined filtering by ground and status and searching by team name.
Depends on: T-015
Acceptance: Filters can be combined and an informative empty state is shown when there are no results.

T-017 [ ] Build match detail and event timeline
Description: Build Django match-detail pages using FastAPI data for match information, current/final score, status, schedule, ground, and chronological events.
Depends on: T-007, T-015
Acceptance: Viewers can open a match and inspect its history.

T-018 [ ] Add live score and status updates
Description: Deliver updates from FastAPI WebSockets to connected Django dashboard and match-detail viewers without manual refresh; provide polling fallback and connection-state feedback.
Depends on: T-015, T-017
Acceptance: Under normal conditions, connected viewers see updates within five seconds; fallback behavior is clear when live connection is unavailable.

T-019 [ ] Make viewer and referee screens responsive and accessible
Description: Support desktop and mobile-sized browsers, keyboard operation, readable status labels, and status cues that do not rely on color alone.
Depends on: T-013, T-015, T-017
Acceptance: Core dashboard and match controls are usable on smaller screens and with a keyboard.

PHASE 5 - SECURITY, QUALITY, AND RELEASE

T-020 [ ] Apply web security protections
Description: Verify secure password hashing, HTTPS production settings, Django UI CSRF/session protections, secure UI-to-API authentication, server-side validation, allowed-origin policy, and FastAPI role-based endpoint protection.
Depends on: T-002, T-005, T-008
Acceptance: Security-related tests pass and production configuration uses secure defaults.

T-021 [ ] Add core behavior and authorization tests
Description: Test API roles and authorization, match lifecycle, score/event consistency, correction audit history, schedule conflicts, Django dashboard data behavior, and UI/API integration.
Depends on: T-004, T-008, T-011, T-014, T-016
Acceptance: Automated tests cover the MVP acceptance criteria in requirements.text.

T-022 [ ] Verify live update and performance targets
Description: Measure dashboard and match-detail response times and live update delivery using an agreed event-day load profile.
Depends on: T-018, T-021
Acceptance: Validate the stated three-second page-load and five-second live-update targets or document measured limitations.

T-023 [ ] Configure deployment, monitoring, and backups
Description: Prepare separate containerized Render Web Services for Django UI and FastAPI API, Render PostgreSQL, operational monitoring, and database backup/restore procedures.
Depends on: T-002, T-003, T-020
Acceptance: Deployment and recovery steps are documented and a restore is verified.

T-024 [ ] Complete MVP acceptance review
Description: Run the acceptance scenarios AC-001 through AC-008 from requirements.text with administrator, referee, and viewer accounts.
Depends on: T-011, T-014, T-016, T-018, T-019, T-021, T-022, T-023
Acceptance: All acceptance scenarios pass or have explicit release-blocking issues recorded.

OPEN DECISIONS - CONFIRM BEFORE FINALIZING PRODUCT SCOPE

D-001 Viewer access: public or sign-in required?
D-002 Competition and season support required at launch?
D-003 Match rules required: halves, match clock, stoppage time, extra time, penalties?
D-004 Referee events in MVP: goals/status only, or cards and substitutions too?
D-005 Can administrators override a ground conflict, and must a reason be recorded? Current implementation assumes yes, requires a reason, and records the override; confirm this policy before production.
D-006 Login identifier: email, username, or both?
D-007 Expected peak concurrent grounds, matches, referees, and viewers?

END OF TASK LIST

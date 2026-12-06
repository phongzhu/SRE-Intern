# Implementation order

The delivered starter covers project setup, basic authentication, navigation and local infrastructure. Use this sequence for the remaining proposal requirements:

1. Agree on Admin/Intern permissions, shared identifiers and review statuses. Implement batches and enrollments in accounts before linking other features to them.
2. The portal now provides account listing, creation, editing, activation, and search without role elevation for ordinary portal admins. Remaining account work includes batches and enrollments, verified email onboarding, password setup/recovery, and login/reset throttling.
3. Build resources, publication states and permission-checked downloads. Keep the VPN request form as an external resource link.
4. Build observations and weekly reports with ownership checks, valid measurement context, revisions and review transitions.
5. Add charts and PDF output from the same authorized records. Use internal templates and restrict asset fetches before accepting user-uploaded content.
6. Build sandbox descriptions, enrollment-based assignments and manual status history. Do not add container management or terminal execution.
7. Implement audit events and recipient-specific notifications with transaction-safe writes, then queued email delivery and retry processing.
8. Complete role/ownership/assignment checks across ordinary pages, HTMX calls, downloads, charts and exports. Add tests for meaningful cross-feature boundaries as each workflow is built.
9. Implement company deployment, release image controls, scheduled jobs, backups and isolated restoration. Record acceptance evidence against the proposal.

## Feature coding conventions

Views handle HTTP and call services/selectors. Forms validate inputs. Services run changes in transactions and coordinate audit/notification writes. Selectors apply authorization to querysets before retrieving records. Permissions contain reusable role and record rules. Keep feature-specific templates within that feature.

The current `is_portal_admin` helper protects starter pages and account management. It does not replace record ownership or assignment rules. The current `email_verified_at` field reserves the data shape; a non-empty email does not prove verification. `/admin/` routes to portal-native User Management; the framework's advanced technical admin remains at `/technical-admin/`.

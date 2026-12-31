# Company deployment work still required

This repository runs a local laptop environment. The included Compose files bind HTTP to loopback and use development settings. Do not expose this setup as the company portal.

Before deployment, complete the proposal's module workflows and acceptance tests. Confirm EC2, VPN routing, private DNS, trusted TLS, SMTP, retention, backup destination, restoration ownership, release approval and image registry policy with the company.

Create a reviewed production Compose configuration with HTTPS Nginx, trusted certificate mounts, runtime secrets, approved image digests, resource limits and EBS-backed persistent storage. Keep app/database ports private, and keep uploaded files behind permission checks. Define backup/restore and email schedules and verify persistence across replacement and restoration.

Configure `config.settings.production` using company-approved runtime credentials and SMTP TLS choices. The `PORTAL_PRODUCTION_REVIEWED=true` flag only acknowledges completion of this work; it does not add any missing infrastructure or security controls. Run Django deployment checks and the proposal's functional and access tests before release.

Sign-in limits identify visitors by the `X-Real-IP` header. The production proxy must replace that header with the visitor's address, as `infrastructure/nginx/local.conf` does, and must not pass through a value the visitor sent.

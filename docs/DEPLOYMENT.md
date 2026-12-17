# Deployment guide

## Single-server quick deploy (Docker Compose)

1. Create an Ubuntu 22.04/24.04 server (≥ 2 GB RAM, 20 GB disk) with Docker Engine + Compose plugin and open ports 80/443 (or 8080 for a private demo).
2. Clone the repository and create `.env.production`:

```bash
git clone https://github.com/Athaher-Sayem/AI-Customer-Support-Agent.git
cd AI-Customer-Support-Agent
cp .env.example .env.production
```

3. Edit `.env.production` and set at least:

```bash
DJANGO_SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))")
FIELD_ENCRYPTION_KEY=$(python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
POSTGRES_PASSWORD=<strong-password>
LLM_API_KEY=<provider-key>
LLM_MODEL=deepseek-v4.1-flash
LLM_BASE_URL=https://opencode.ai/inference/go/openai/v1
DJANGO_ALLOWED_HOSTS=your-domain.example,localhost
DJANGO_SECURE_COOKIES=true
DJANGO_SECURE_SSL_REDIRECT=true
PUBLIC_BASE_URL=https://your-domain.example
DASHBOARD_URL=https://your-domain.example/app/
SENTRY_DSN=            # optional
```

4. Start the stack (backend, celery worker, beat, frontend nginx, PostgreSQL + pgvector, Redis):

```bash
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
```

5. Verify:

```bash
./scripts/smoke_stack.ps1 -BaseUrl http://localhost:8080   # PowerShell
# or: curl -fsS http://localhost:8080/api/health/
```

6. Create an owner account and seed the demo store if desired:

```bash
docker compose -f docker-compose.prod.yml exec backend python manage.py createsuperuser
docker compose -f docker-compose.prod.yml exec backend python manage.py seed_demo_store --reset
# The command prints the demo widget public key; set VITE_WIDGET_KEY and rebuild frontend to embed the live hero widget.
```

## TLS

Terminate TLS with a reverse proxy (Caddy, nginx, Traefik) or cloud load balancer in front of the `frontend` port, forwarding `X-Forwarded-Proto: https`. Keep `DJANGO_SECURE_COOKIES=true`; enable HSTS with `DJANGO_SECURE_HSTS_SECONDS=31536000` once HTTPS is confirmed.

## Widget embedding

Dashboard → Settings → Widget keys shows the public key, embed snippet and allowed-domain list. On the customer site:

```html
<script src="https://your-domain.example/widget.js" data-key="wk_..." async></script>
```

Set `data-api-base="https://your-domain.example"` if the widget is hosted on a different origin than the API. Add customer domains to the allowed-domain list; leave empty only for open demos. Rotate a key if it leaks — the old key stops immediately.

## Backups & restore

```bash
# Database
docker compose -f docker-compose.prod.yml exec -T db pg_dump -U asc asc | gzip > backup-$(date +%F).sql.gz
gunzip -c backup-YYYY-MM-DD.sql.gz | docker compose -f docker-compose.prod.yml exec -T db psql -U asc asc
# Media volume + backend data volume (contains auto-generated dev FIELD_ENCRYPTION_KEY when not provided)
docker run --rm -v ai-customer-support-agent_media:/data -v "$PWD":/backup alpine tar czf /backup/media.tgz -C /data .
docker run --rm -v ai-customer-support-agent_backend_data:/data -v "$PWD":/backup alpine tar czf /backup/backend-data.tgz -C /data .
```

## Updating

```bash
git pull
docker compose -f docker-compose.prod.yml up -d --build   # entrypoint runs migrations + collectstatic
./scripts/smoke_stack.ps1
```

## Logs & troubleshooting

- `docker compose -f docker-compose.prod.yml logs -f backend worker beat frontend`
- `GET /api/health/` returns `{"status":"ok","db":"ok","cache":"ok"}`; cache failures report `"cache":"degraded"` while staying 200, database failures return 503 without exception details.
- Production logs are JSON via `python-json-logger`; set `DJANGO_LOG_LEVEL` to adjust.
- No LLM key configured: the bot returns localized fallback/escalation replies and still opens tickets.
- Blank `FIELD_ENCRYPTION_KEY` in Docker generates a persistent key at `/app/data/field_key` (mode 600) and logs only the path.

## Security checklist

- Never commit `.env` / `.env.production`; only `.env.example` is tracked.
- Use a read-only database user for connections; the dashboard warns when write access is detected.
- Keep `DEBUG=false`, secure cookies and HTTPS redirect on; restrict `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`.
- Database and Redis ports are not published in `docker-compose.prod.yml`.
- Configure allowed widget domains and rotate keys when needed.
- Back up PostgreSQL and the media/data volumes; test a restore.

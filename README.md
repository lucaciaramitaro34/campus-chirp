# Campus Chirp

Campus Chirp is a database-backed Twitter clone developed
for a Database Systems final project.

## Features

- Chronological tweet feed with pagination
- Account creation and password validation
- Login and logout
- Authenticated message creation
- Relevance-ranked full-text search using RUM
- Search term highlighting
- Trigram-based spelling suggestions
- Parameterized SQL queries
- Hashed passwords and CSRF protection

## Technology Stack

- Python
- Flask
- Jinja2
- HTML and CSS
- PostgreSQL
- Gunicorn
- Nginx
- Docker Compose
- GitHub Actions

## Architecture

Development uses Flask/Gunicorn and PostgreSQL.

Production adds Nginx as a reverse proxy and uses a
restricted PostgreSQL account for application queries.

Database storage persists independently of the containers.

## Production Dataset

The deployed application uses the historical normalized
Twitter dataset from previous coursework.

| Component | Size |
|---|---:|
| Historical user records | 70,543,133 |
| Historical tweets | 31,514,424 |
| Vocabulary tokens | 22,908,183 |
| Database | 39 GB |
| RUM index | 4,082 MB |

## Development Setup

Clone the repository and create an environment file:

    cp .env.example .env.dev

Replace placeholder credentials and secrets, then run:

    docker compose --env-file .env.dev up -d --build

The development website is available on port 15000.

The database schema initializes automatically when a fresh
PostgreSQL data directory is created.

## Production Setup

Create a production environment configuration:

    cp .env.example .env.prod

Set secure, distinct database passwords and a random secret
key. Use URL-safe passwords for the database connection URI.

Set APP_DB_USER and APP_DB_PASSWORD for the restricted
application account.

For a fresh database, leave DB_DATA_DIR unset or point it
at a new, dedicated directory.

Start the production stack:

    docker compose --env-file .env.prod \
        -f docker-compose.prod.yml up -d --build

The production website uses port 15001. Use this port only
on an authorized network and where it is available.

Verify startup:

    curl http://127.0.0.1:15001/health

Fresh database initialization automatically creates the
schema, indexes, extensions, sequences, and restricted
application database role.

## Historical Database Integration

The deployed database reuses an existing PostgreSQL 13
normalized Twitter database.

The migrations are located in:

    services/postgres/migrations/

They must be reviewed and applied in order to a compatible,
backed-up historical database.

Never run two PostgreSQL servers against the same physical
database directory.

The historical tables preserve their original structure,
including duplicate historical user IDs. The fresh schema
uses independent surrogate primary keys.

New application account and tweet IDs are negative to avoid
collisions with positive historical Twitter IDs.

## Data Loading

The repository provides two data-loading scripts:

- scripts/seed_test_data.py: small development fixtures
- scripts/seed_bulk_data.sql: one million synthetic users
  and one million synthetic tweets

For small fixtures, run against an independent development
database:

    docker compose --env-file .env.dev exec web \
        python /app/scripts/seed_test_data.py

The bulk loader requires an empty, isolated database named
chirp_bulk with an initialization user named chirp_bulk.

Configure these values in a separate environment file and
use a new database directory, never the historical directory.

Start only the isolated database service, then execute:

    docker compose --env-file .env.bulk \
        -f docker-compose.prod.yml \
        -p campus-chirp-bulk exec -T db \
        psql -U chirp_bulk -d chirp_bulk \
        -v ON_ERROR_STOP=1 < scripts/seed_bulk_data.sql

The bulk loader was verified to generate both million-row
tables successfully in approximately 95 seconds.

## Database Indexes

- B-tree index for chronological tweet pagination
- B-tree indexes for user and username lookup
- RUM index for relevance-ranked full-text search
- GIN trigram index for spelling suggestions
- Unique indexes for application identifiers

Search performance was improved by retrieving the relevant
page of tweets before looking up author information.

## Testing

The GitHub Actions workflow builds and starts the development
containers, verifies application health, initializes an isolated
test database, and runs the integration tests.

Tests must never be executed against the historical database.

All five integration tests passed locally after the final
search optimization.

## Performance

Production homepage requests returned in approximately
20–22 milliseconds.

Measured production search requests returned in approximately
31–931 milliseconds.

See PERFORMANCE.md for benchmark details.

Search results are ordered by RUM relevance. Equal relevance
scores do not guarantee deterministic ordering across pages.

## Security

- Parameterized SQL queries
- Hashed passwords
- Restricted production database permissions
- CSRF protection
- Escaped user-generated content
- Environment files excluded from Git

The current demonstration deployment uses HTTP. Do not use
real or reused passwords.

## Shutdown

    docker compose --env-file .env.dev down

    docker compose --env-file .env.prod \
        -f docker-compose.prod.yml down

Persistent database storage is preserved.

Do not use the volume-removal option on databases that
contain valuable data.

FROM postgis/postgis:13-3.5

# Use archived PostgreSQL and Debian repositories
RUN find /etc/apt/sources.list.d/ -type f \
    -exec sed -i 's|apt.postgresql.org/pub/repos/apt|apt-archive.postgresql.org/pub/repos/apt|g' {} + \
    && printf '%s\n' \
        'deb https://archive.debian.org/debian bullseye main' \
        'deb https://archive.debian.org/debian-archive/debian-security bullseye-security main' \
        > /etc/apt/sources.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends postgresql-13-rum \
    && rm -rf /var/lib/apt/lists/*

COPY schema.sql /docker-entrypoint-initdb.d/001-schema.sql
COPY init_app_role.sh /docker-entrypoint-initdb.d/002-app-role.sh

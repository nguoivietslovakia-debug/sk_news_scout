# Production image: builds the admin SPA and serves it with Caddy (automatic HTTPS),
# reverse-proxying the API on the same origin. Audit 2026-12: replaces `npm run dev`.
FROM node:20-alpine AS build
WORKDIR /src
COPY admin_web/package.json admin_web/package-lock.json ./
RUN npm ci
COPY admin_web/ ./
ARG VITE_API_BASE_URL
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

FROM caddy:2-alpine
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /src/dist /srv/admin

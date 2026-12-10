# syntax=docker/dockerfile:1
# Build context: repository root (needs config/botconfig.json).
FROM oven/bun:1 AS build
WORKDIR /repo/webapp
COPY webapp/package.json webapp/bun.lock ./
RUN bun install --frozen-lockfile
COPY config /repo/config
COPY webapp ./
RUN bun run build

FROM nginx:1-alpine
COPY webapp/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /repo/webapp/dist /usr/share/nginx/html
EXPOSE 8080

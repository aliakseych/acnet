# Static build. Build context must be the repository root:
#   docker build -f site/Dockerfile -t acnet-site .
FROM oven/bun:1 AS build
WORKDIR /repo
COPY config ./config
COPY legal ./legal
COPY site ./site
WORKDIR /repo/site
RUN bun install --frozen-lockfile && bun run build:only

FROM nginx:1.27-alpine
COPY site/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /repo/site/dist /usr/share/nginx/html
EXPOSE 80

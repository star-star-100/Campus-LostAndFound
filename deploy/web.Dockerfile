FROM node:24-bookworm-slim AS build

WORKDIR /app
COPY package.json package-lock.json ./
COPY frontend/package.json ./frontend/
COPY desktop/package.json ./desktop/
ENV ELECTRON_SKIP_BINARY_DOWNLOAD=1
RUN npm ci --workspace frontend
COPY frontend/ ./frontend/
RUN npm run build:web

FROM nginx:1.28-alpine
COPY --from=build /app/frontend/dist-web/ /usr/share/nginx/html/
COPY deploy/nginx.conf /etc/nginx/templates/default.conf.template

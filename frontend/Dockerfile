# ── Сборка: полный тулчейн нужен только на этой стадии ──
FROM node:24-alpine AS builder

WORKDIR /app

# Сначала манифесты: слой кэшируется, пока не изменятся зависимости
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .

# VITE_API_URL можно задать при сборке: --build-arg VITE_API_URL=https://api.example.com
# По умолчанию пусто — запросы идут на тот же origin, nginx проксирует /api/ на бэкенд.
ARG VITE_API_URL=""
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build

# ── Рантайм: только nginx и готовая статика — ни Node, ни node_modules ──
FROM nginxinc/nginx-unprivileged:1.29-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 8080
FROM node:22-alpine AS builder

WORKDIR /app
COPY package.json package-lock.json ./
COPY packages/design/package.json packages/design/package.json
COPY dashboard/package.json dashboard/package.json
COPY widget/package.json widget/package.json
COPY landing/package.json landing/package.json
RUN npm ci

COPY packages packages
COPY dashboard dashboard
COPY widget widget
COPY landing landing
COPY scripts scripts

ARG VITE_API_BASE_URL=
ARG VITE_WIDGET_KEY=
ARG VITE_WIDGET_URL=/widget.js
ARG VITE_SITE_URL=http://localhost:8080
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL} \
    VITE_WIDGET_KEY=${VITE_WIDGET_KEY} \
    VITE_WIDGET_URL=${VITE_WIDGET_URL} \
    VITE_SITE_URL=${VITE_SITE_URL}

RUN npm run build --workspace widget \
    && npm run build --workspace dashboard \
    && npm run build --workspace landing

FROM nginx:1.27-alpine AS runtime

COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/landing/dist /usr/share/nginx/html
COPY --from=builder /app/dashboard/dist /usr/share/nginx/html/app
COPY docs/demo.html /usr/share/nginx/html/demo.html

EXPOSE 80

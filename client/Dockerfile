# Repo path: client/Dockerfile   (build context: ./client)

# ---------- build the Vite app ----------
FROM node:22-alpine AS build
WORKDIR /app

COPY package*.json ./
RUN npm ci

COPY . .

# Vite bakes VITE_* values into the bundle at build time, so they are build args.
ARG VITE_SERVER_BASE_URL
ARG VITE_FIREBASE_API_KEY
ARG VITE_REACT_APP_RECAPTCHA_SITE_KEY
ENV VITE_SERVER_BASE_URL=$VITE_SERVER_BASE_URL \
    VITE_FIREBASE_API_KEY=$VITE_FIREBASE_API_KEY \
    VITE_REACT_APP_RECAPTCHA_SITE_KEY=$VITE_REACT_APP_RECAPTCHA_SITE_KEY

RUN npm run build

# ---------- serve the static files ----------
FROM caddy:2-alpine
COPY --from=build /app/dist /srv
COPY Caddyfile.static /etc/caddy/Caddyfile
EXPOSE 80

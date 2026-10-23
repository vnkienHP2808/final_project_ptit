# ---- Build stage ----
FROM node:18-alpine AS build
WORKDIR /app

# Biến môi trường lúc build: base URL axios gọi đến (khớp VITE_BACKEND_URL trong .env.example)
ARG VITE_BACKEND_URL=http://localhost:8080/api
ENV VITE_BACKEND_URL=$VITE_BACKEND_URL

COPY package*.json ./
RUN npm ci

COPY . .
RUN npm run build

# ---- Runtime stage: nginx phục vụ SPA + proxy /api về backend ----
FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]

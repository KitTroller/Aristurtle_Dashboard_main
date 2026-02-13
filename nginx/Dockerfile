# Stage 1: Build the Rosbag Manager React frontend
FROM node:20-alpine AS frontend-build

WORKDIR /app

# Install dependencies first (better Docker cache)
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

# Copy source and build
COPY frontend/ ./
ARG VITE_API_BASE_URL=/rosbags
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

# Stage 2: nginx with built frontend + gateway static pages
FROM nginx:alpine

# Remove default nginx config
RUN rm /etc/nginx/conf.d/default.conf

# Copy nginx configuration
COPY nginx/nginx.conf /etc/nginx/nginx.conf

# Copy built frontend → /usr/share/nginx/rosbags/
COPY --from=frontend-build /app/dist /usr/share/nginx/rosbags/

# Copy gateway static pages → /usr/share/nginx/gateway/
COPY gateway/static/ /usr/share/nginx/gateway/

EXPOSE 80 443
CMD ["nginx", "-g", "daemon off;"]

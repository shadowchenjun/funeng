FROM node:20-alpine AS frontend-build
WORKDIR /build/frontend
ENV npm_config_registry=https://registry.npmmirror.com
COPY frontend/package.json ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM node:20-alpine AS admin-build
WORKDIR /build/admin
ENV npm_config_registry=https://registry.npmmirror.com
COPY admin/package.json ./
RUN npm install --no-audit --no-fund
COPY admin/ ./
RUN npx vite build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/ \
    PIP_TRUSTED_HOST=mirrors.aliyun.com
WORKDIR /app
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ ./backend/
COPY --from=frontend-build /build/frontend/dist/ ./frontend/dist/
COPY --from=admin-build /build/admin/dist/ ./admin/dist/
COPY start.sh ./start.sh
RUN chmod +x ./start.sh && mkdir -p /app/uploads
WORKDIR /app/backend
EXPOSE 8080
CMD ["/app/start.sh"]

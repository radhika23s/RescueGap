FROM node:22-bookworm-slim AS build
WORKDIR /app/web
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web/src ./src
COPY web/build.mjs ./
COPY examples ../examples
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY rescuegap ./rescuegap
COPY examples ./examples
COPY --from=build /app/web/dist ./web/dist
USER 65534
EXPOSE 8000
CMD ["python","-m","uvicorn","rescuegap.api:app","--host","0.0.0.0","--port","8000"]

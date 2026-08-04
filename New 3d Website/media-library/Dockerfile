FROM node:20-bookworm-slim

# Install FFmpeg + ExifTool (for video poster frames and EXIF writing)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    exiftool \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install dependencies first (layer cache)
COPY package*.json ./
RUN npm ci --omit=dev

# Copy source
COPY src/ ./src/
COPY public/ ./public/

# Storage volume — images/videos/docs live here
RUN mkdir -p /app/storage/originals /app/storage/processed /app/storage/tmp

EXPOSE 3000
CMD ["node", "src/server.js"]

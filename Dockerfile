# ── Stage 1: Node.js + Remotion ────────────────────────────────────────────────
FROM node:22-bookworm-slim AS remotion-builder

WORKDIR /app/remotion-app

# Install Remotion dependencies
COPY remotion-app/package.json ./
RUN npm install

# Copy Remotion source
COPY remotion-app/ ./

# Install Chromium for Remotion rendering
RUN apt-get update && apt-get install -y --no-install-recommends \
    chromium \
    && rm -rf /var/lib/apt/lists/*

ENV PUPPETEER_SKIP_CHROMIUM_DOWNLOAD=true
ENV CHROMIUM_PATH=/usr/bin/chromium
ENV REMOTION_CHROME_EXECUTABLE=/usr/bin/chromium
ENV CHROMIUM_FLAGS="--no-sandbox --disable-setuid-sandbox --disable-dev-shm-usage --disable-gpu"


# ── Stage 2: Python + Manim + API ─────────────────────────────────────────────
FROM python:3.11-slim-bookworm AS final

# Install system dependencies for Manim (Cairo, Pango, FFmpeg) and Node.js
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libcairo2-dev \
    libpango1.0-dev \
    pkg-config \
    build-essential \
    # Manim LaTeX support (optional, makes image larger)
    # texlive-latex-base \
    # texlive-fonts-recommended \
    # Node.js for Remotion rendering
    curl \
    gnupg \
    # Chromium for Remotion rendering
    chromium \
    && rm -rf /var/lib/apt/lists/*

ENV PUPPETEER_SKIP_CHROMIUM_DOWNLOAD=true
ENV CHROMIUM_PATH=/usr/bin/chromium
ENV REMOTION_CHROME_EXECUTABLE=/usr/bin/chromium
ENV CHROMIUM_FLAGS="--no-sandbox --disable-setuid-sandbox --disable-dev-shm-usage --disable-gpu"

# Install Node.js 22
RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy Python project and install
COPY pyproject.toml ./
RUN pip install --upgrade pip setuptools && pip install --no-cache-dir -e ".[dev]"

# Copy Remotion build from stage 1
COPY --from=remotion-builder /app/remotion-app ./remotion-app
# Chromium is installed via apt in the final stage, no cache copy needed

# Copy application code
COPY api/ ./api/
COPY core/ ./core/
COPY sfx/ ./sfx/
COPY templates/ ./templates/
COPY static/ ./static/
COPY worker.py ./

# Create output directory
RUN mkdir -p /app/output

# Expose API port
EXPOSE 8000

# Default: run the API server
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]

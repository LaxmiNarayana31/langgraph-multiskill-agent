FROM python:3.12-slim

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Set working directory
WORKDIR /app

# Copy dependency files
COPY pyproject.toml uv.lock ./

# Install dependencies using uv. This will automatically create a .venv
RUN uv sync --no-dev

# Copy the application code
COPY . .

# Expose backend port
EXPOSE 8000

# Start the application using uv run to use the created .venv
CMD ["uv", "run", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

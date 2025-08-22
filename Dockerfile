# Start from a lean, official Python base image
FROM python:3.10-slim

# Set the working directory inside the container
WORKDIR /app

# Set an environment variable to ensure Python outputs logs immediately
ENV PYTHONUNBUFFERED 1

# Copy the requirements file first to leverage Docker's build cache
COPY requirements.txt requirements.txt

# Install the Python dependencies
RUN pip install --no-cache-dir --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt

# Copy the entire 'app' directory into the container
COPY . /app

# The container will not run anything by default.
# We will specify the command to run in the docker-compose.yml file.
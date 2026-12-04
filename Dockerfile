# Wisecow application, packed into a Docker image.
#
# What the app needs (read from the app itself, wisecow.sh):
#   - Bash, because the app is a Bash script.
#   - fortune-mod (the `fortune` command) and cowsay: the script prints
#     a random fortune inside a talking cow.
#   - netcat-openbsd (the `nc` command with the -lN flags): the script
#     listens for web requests on port 4499 with `nc -lN 4499`.
#   - curl, only so the container can check its own health.
#
# Build it (from this folder):
#   docker build -t wisecow:latest .
# Run it:
#   docker run -p 4499:4499 wisecow:latest
# Then open http://localhost:4499 in a browser.
#
# Docker is not installed on the machine where this was written, so the
# image has NOT been built here. The file was written from the app's real
# needs and the app itself was run on this machine to prove it works.

FROM ubuntu:24.04

# Install everything the app needs, then clean up the package lists so the
# image stays small. fortune and cowsay live in /usr/games on Ubuntu.
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        fortune-mod \
        cowsay \
        netcat-openbsd \
        curl && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

ENV PATH="/usr/games:${PATH}"

WORKDIR /app

# The application itself. Written by nyrahul (Apache-2.0); see README.md.
COPY wisecow.sh /app/wisecow.sh
RUN chmod +x /app/wisecow.sh

# Run as a normal user, not root: the app only needs to listen on port
# 4499 (above 1024, so no root needed) and write one small file in /app.
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 4499

# The app answers any web request with HTTP 200, so asking the app itself
# is a real health check: if curl gets a 200 back, the cow is alive.
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:4499/ || exit 1

CMD ["./wisecow.sh"]

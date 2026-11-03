#!/usr/bin/env bash
# The deploy workflow's checks on the laptop, before a push to main deploys: the tests, the image build,
# and the built app serving its health check and a PDF. No key goes into the container, so no answer is asked.
# The laptop builds for its own CPU (arm64 on a Mac); Cloud Run runs amd64, so a CPU-specific wheel can still differ.
set -euo pipefail
cd "$(dirname "$0")/.."
uv run pytest -q
docker build -q -t pharma-docs-rag:local . >/dev/null
id=$(docker run -d --rm -p 8599:8080 pharma-docs-rag:local)
trap 'docker stop "$id" >/dev/null' EXIT
for _ in $(seq 60); do curl -sf localhost:8599/_stcore/health >/dev/null && break; sleep 1; done
curl -sf localhost:8599/_stcore/health >/dev/null
curl -sf -o /dev/null localhost:8599/app/static/pdfs/AAMkeynoteChoe2021.pdf
echo "local CI passed: tests, image build, health check, PDF"

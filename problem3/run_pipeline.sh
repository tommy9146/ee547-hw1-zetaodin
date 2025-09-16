#!/bin/bash
set -e
docker compose build
docker compose down -v || true
docker compose up --abort-on-container-exit
docker compose down
#!/usr/bin/env bash
echo '### RelayOS Verification' >> "$GITHUB_STEP_SUMMARY"
pytest -q >> "$GITHUB_STEP_SUMMARY"

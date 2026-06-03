#!/usr/bin/env python3
"""Local test runner — executes the TrumpCall pipeline immediately."""

from dotenv import load_dotenv

load_dotenv()

from app import run_pipeline

if __name__ == "__main__":
    run_pipeline()

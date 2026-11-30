"""Shared test set-up: the existing tests use the labelled development mocks, even on a
machine where the trained research models are installed. The research tests build
the research router themselves (and skip when the models are not installed)."""

import os

os.environ.setdefault("AI_MODELS", "mock")

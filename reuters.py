#!/usr/bin/env python3
"""Generate Reuters Technology RSS from the Reuters Technology section."""
from news_feeds import REUTERS, generate

if __name__ == "__main__":
    generate(REUTERS)

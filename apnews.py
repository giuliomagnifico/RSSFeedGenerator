#!/usr/bin/env python3
"""Generate AP News Technology RSS from the AP Flipboard magazine."""
from news_feeds import AP, generate

if __name__ == "__main__":
    generate(AP)

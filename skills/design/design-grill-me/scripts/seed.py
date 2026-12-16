#!/usr/bin/env python3
"""Print a long random alphanumeric seed for the Discover phase.

The model can't act randomly on its own, so variety is injected from outside
(the "String Seed of Thought" idea): the model reads this string for patterns
and lets them push the design directions somewhere it wouldn't go by default.
"""
import secrets
import string
import sys

length = int(sys.argv[1]) if len(sys.argv) > 1 else 64
alphabet = string.ascii_letters + string.digits
print("".join(secrets.choice(alphabet) for _ in range(length)))

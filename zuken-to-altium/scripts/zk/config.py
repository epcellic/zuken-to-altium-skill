"""Run settings, filled in by zuken2altium.py before the other modules are imported."""
import json, os
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'assets')
SRC = OUT = None
TEMPLATE = os.path.join(ASSETS, 'altium_template.txt')
PROFILE = json.load(open(os.path.join(ASSETS, 'profile.json'), encoding='utf-8'))
WARN = []                      # things the user must be told about


class ConvertError(Exception):
    """The file holds something the decoder does not understand. Never guess: a wrong board can look right."""


def warn(msg):
    if msg not in WARN:
        WARN.append(msg)

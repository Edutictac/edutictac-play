"""Contingut H5P que genera Play, sense arrancar el servidor."""

import html
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))

from playcore.h5p import activity_content, package_files  # noqa: E402
from playcore.validation import validate_activity  # noqa: E402

PAYLOAD = '<img src=x onerror="alert(1)">'


def valid(**payload):
    activity, errors = validate_activity({"title": "Prova", "question": "Enunciat", "language": "es", **payload})
    assert not errors, errors
    return activity


def test_matching_labels_are_escaped_for_the_player():
    activity = valid(type="matching", pairs=[{"left": "a", "right": PAYLOAD}, {"left": "c", "right": "Tom & Jerry"}])
    labels = [zone["label"] for zone in activity_content(activity)["question"]["task"]["dropZones"]]
    # DragQuestion passa l'etiqueta per innerHTML per a traure'n el text.
    assert labels == [html.escape(PAYLOAD), "Tom &amp; Jerry"]


def test_memory_alternative_text_survives_two_html_passes():
    activity = valid(type="memory", cards=[{"text": PAYLOAD}, {"text": "Tom & Jerry"}])
    alternatives = [card["imageAlt"] for card in activity_content(activity)["cards"]]
    # MemoryGame descodifica el text una vegada i després l'assigna a innerHTML.
    assert "<" not in html.unescape(alternatives[0])
    assert [html.unescape(html.unescape(value)) for value in alternatives] == [PAYLOAD, "Tom & Jerry"]

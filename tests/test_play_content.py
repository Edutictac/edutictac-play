"""Contingut H5P que genera Play, sense arrancar el servidor."""

import html
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))

from playcore.h5p import H5P_TEXT, VALENCIAN_TEXT, activity_content, package_files  # noqa: E402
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


SAMPLES = {
    "multiple-choice": {"answers": [{"text": "a", "correct": True}, {"text": "b", "correct": False}]},
    "true-false": {"correct": True},
    "memory": {"cards": [{"text": "a"}, {"text": "b"}]},
    "matching": {"pairs": [{"left": "a", "right": "b"}, {"left": "c", "right": "d"}]},
    "classify": {"categories": [{"name": "a"}, {"name": "b"}], "items": [{"text": value, "category": 0} for value in "abc"]},
    "ordering": {"categories": [{"name": value} for value in "123"], "items": [{"text": value, "category": index} for index, value in enumerate("abc")]},
    "fill-blanks": {"text": "Una *paraula* sola"},
    "drag-text": {"text": "Una *paraula* sola"},
    "mark-words": {"text": "Una *paraula* sola"},
    "find-words": {"words": ["casa", "gat", "gos", "peix"]},
    "dialog-cards": {"cards": [{"front": value, "back": value} for value in "abc"]},
    "crossword": {"words": [{"answer": value, "clue": "x"} for value in ("casa", "gat", "gos", "peix")]},
}
SAMPLES["compound"] = {"activities": [
    {"type": kind, "title": "Pas", "question": "Enunciat", **SAMPLES[kind]} for kind in ("true-false", "matching")
]}
LIBRARIES = Path(__file__).parents[1] / "h5p-libraries"


def missing_texts(fields, value, prefix=""):
    """Textos amb valor per defecte (en anglés) que l'exportació no indica."""

    value = value if isinstance(value, dict) else {}
    for field in fields:
        name = field.get("name")
        if field.get("type") == "group":
            if len(field["fields"]) > 1:
                yield from missing_texts(field["fields"], value.get(name), f"{prefix}{name}.")
        elif field.get("type") == "text" and field.get("default") and name not in value:
            yield prefix + name


@pytest.mark.parametrize("kind", SAMPLES)
def test_player_never_falls_back_to_english_defaults(kind):
    activity = valid(type=kind, **SAMPLES[kind])
    library = json.loads(package_files(activity)["h5p.json"])["mainLibrary"]
    folder = next(LIBRARIES.glob(f"{library}-*"))
    semantics = json.loads((folder / "semantics.json").read_text(encoding="utf-8"))
    missing = set(missing_texts(semantics, activity_content(activity))) - {"lookNFeel.themeColor"}
    assert not missing


def test_every_language_defines_the_same_player_texts():
    assert set(H5P_TEXT["es"]) == set(H5P_TEXT["ca"]) == set(H5P_TEXT["en"]) == set(VALENCIAN_TEXT)


@pytest.mark.parametrize("kind", SAMPLES)
def test_valencian_activities_do_not_mix_spanish(kind):
    activity = valid(type=kind, **{**SAMPLES[kind], "language": "va"})
    assert activity["language"] == "ca" and activity["language_variant"] == "va"
    assert json.loads(package_files(activity)["h5p.json"])["language"] == "ca"
    content = json.dumps(activity_content(activity), ensure_ascii=False)
    for spanish in ("Comprobar", "Siguiente", "Intentarlo", "Posición", "Puntuación", "Mostrar", "palabra"):
        assert spanish not in content


def test_valencian_true_false_uses_valencian_forms():
    texts = activity_content(valid(type="true-false", correct=True, language="va"))["l10n"]
    assert (texts["trueText"], texts["falseText"], texts["checkAnswer"]) == ("Verdader", "Fals", "Comprova")


def test_fill_blanks_shows_the_question_written_by_the_author():
    content = activity_content(valid(type="fill-blanks", text="El *Sol* crema"))
    assert content["text"] == "<p>Enunciat</p>"


WEBP = "data:image/webp;base64,UklGRjwAAABXRUJQVlA4IDAAAADQAQCdASoCAAIAAUAmJaACdLoB+AADsAD+8ut//NgVzXPv9//S4P0uD9Lg/9KQAAA="


@pytest.mark.parametrize("kind,categories,items", [
    ("classify", 2, 3), ("classify", 4, 12), ("ordering", 3, 3), ("ordering", 12, 12), ("ordering", 2, 12),
])
@pytest.mark.parametrize("text,image", [("Gat", ""), ("Paraules llargues de prova " * 5, WEBP)])
def test_sorting_board_has_room_for_everything(kind, categories, items, text, image):
    activity = valid(
        type=kind,
        categories=[{"name": f"Categoria {index}"} for index in range(categories)],
        items=[{"text": f"{index} {text}", "category": index % categories, "image": image} for index in range(items)],
    )
    question = activity_content(activity)["question"]
    size = question["settings"]["size"]
    task = question["task"]
    boxes = [
        (part["x"] * size["width"] / 100, part["y"] * size["height"] / 100, part["width"] * 16, part["height"] * 16)
        for part in task["elements"] + task["dropZones"]
    ]
    for x, y, width, height in boxes:
        assert x >= 0 and y >= 0 and x + width <= size["width"] and y + height <= size["height"]
    for index, (x, y, width, height) in enumerate(boxes):
        for other_x, other_y, other_width, other_height in boxes[index + 1:]:
            assert x + width <= other_x or other_x + other_width <= x or y + height <= other_y or other_y + other_height <= y


def test_sorting_accepts_wrong_answers_and_hides_the_solution_order():
    activity = valid(type="ordering", **SAMPLES["ordering"])
    content = activity_content(activity)
    task = content["question"]["task"]
    cards = task["elements"][:3]
    assert content["behaviour"]["showTitle"] is True
    assert all(card["dropZones"] == ["0", "1", "2"] for card in cards)
    assert [zone["correctElements"] for zone in task["dropZones"]] == [["0"], ["1"], ["2"]]
    assert [card["y"] for card in cards] != sorted(card["y"] for card in cards)
    assert activity_content(activity)["question"] == content["question"]


def test_words_accept_valencian_letters_and_reject_silent_cuts():
    words = ["façana", "plàtan", "història", "veïna"]
    assert valid(type="find-words", words=words)["words"] == words
    pool = activity_content(valid(type="find-words", words=words))["behaviour"]["fillPool"]
    assert set("".join(words)) <= set(pool)
    clues = [{"answer": word, "clue": "Pista"} for word in words]
    assert [word["answer"] for word in valid(type="crossword", words=clues)["words"]] == words
    clues[0] = {"answer": "electroencefalografista", "clue": "Pista"}
    _, errors = validate_activity({"type": "crossword", "title": "a", "question": "b", "words": clues})
    assert errors


def test_long_memory_text_is_split_and_never_cut():
    text = "La fotosíntesi de les plantes verdes transforma la llum del sol en aliment & oxigen"
    svg = package_files(valid(type="memory", cards=[{"text": text}, {"text": "Gat"}]))["content/card-0.svg"].decode()
    lines = re.findall(r"<tspan[^>]*>([^<]*)</tspan>", svg)
    assert len(lines) > 1 and html.unescape(" ".join(lines)) == text


def test_challenge_keeps_the_credits_of_its_steps():
    credit = "Autoria de prova · CC BY 4.0"
    step = {"type": "matching", "title": "Pas", "question": "Enunciat", "pairs": [
        {"left": "a", "right": "b", "leftImage": WEBP, "leftImageCredit": credit}, {"left": "c", "right": "d"},
    ]}
    activity = valid(type="compound", activities=[step, {"type": "true-false", "title": "Pas", "question": "Enunciat", "correct": True}])
    assert credit in package_files(activity)["content/CREDITS.txt"].decode()


@pytest.mark.parametrize("kind", ["fill-blanks", "mark-words"])
def test_texts_keep_the_line_breaks_of_the_author(kind):
    content = activity_content(valid(type=kind, text="Un *vers*\r\ni un *altre*"))
    text = content["questions"][0] if kind == "fill-blanks" else content["textField"]
    assert "*vers*<br>i un" in text


@pytest.mark.parametrize("payload", [[], "text", None, 3])
def test_non_object_payloads_are_rejected(payload):
    assert validate_activity(payload) == (None, ["Datos no válidos."])


def test_only_recent_previews_stay_in_memory(monkeypatch):
    from playcore import store

    monkeypatch.setattr(store, "PREVIEWS", {})
    monkeypatch.setattr(store, "MAX_PREVIEWS", 3)
    for number in range(5):
        store.remember_preview({"id": f"preview-{number:08d}"})
    assert list(store.PREVIEWS) == [f"preview-{number:08d}" for number in (2, 3, 4)]


def test_challenge_steps_inherit_the_valencian_variant():
    step = {"type": "true-false", "title": "Pas", "question": "Enunciat", "correct": True}
    activity = valid(type="compound", language="va", activities=[step, step])
    assert [child.get("language_variant") for child in activity["activities"]] == ["va", "va"]


def test_crossword_warns_about_words_that_do_not_fit():
    words = [{"answer": value, "clue": "x"} for value in ("planeta", "muntanya", "bosc", "riu")]
    texts = activity_content(valid(type="crossword", words=words))["l10n"]
    assert "@words" in texts["problematicWords"] and texts["problematicWords"] == texts["probematicWords"]

"""Construcció dels paquets H5P i textos de les interfícies per idioma."""

from __future__ import annotations

import base64
import binascii
import html
import json
import math
import random
import re
import textwrap
import uuid
from pathlib import Path

from .config import LIBRARIES_DIR, MAX_AUDIO_BYTES, MAX_MATCHING_IMAGE_BYTES

COMPOUND_CHILD_TYPES = {
    "multiple-choice",
    "true-false",
    "fill-blanks",
    "drag-text",
    "mark-words",
    "matching",
    "classify",
    "ordering",
}

def matching_side_markup(pair: dict, side: str) -> str:
    text = safe_text(pair.get(side, ""), 120)
    image = str(pair.get(f"{side}Image", "") or "")
    if not valid_matching_image(image):
        return text
    return f'<img src="{html.escape(image, quote=True)}" alt="{text}" style="max-width:100%;max-height:96px;display:block;margin:auto"><span>{text}</span>'


def matching_item_markup(item: dict) -> str:
    text = safe_text(item.get("text", ""), 120)
    image = str(item.get("image", "") or "")
    if not valid_matching_image(image):
        return text
    return f'<img src="{html.escape(image, quote=True)}" alt="{text}" style="max-width:100%;max-height:96px;display:block;margin:auto"><span>{text}</span>'


def text_with_breaks(value: object) -> str:
    """Escaped text that keeps the author's line breaks."""

    return re.sub(r"\r\n|\r|\n", "<br>", safe_text(value))


def card_svg(text: str) -> bytes:
    """Memory card with the whole text, split in lines that fit the picture."""

    size, columns = next(((size, columns) for limit, size, columns in ((44, 24, 21), (84, 20, 26)) if len(text) <= limit), (16, 32))
    lines = textwrap.wrap(text, columns) or [""]
    top = 90 - (len(lines) - 1) * size * 0.6
    spans = "".join(f'<tspan x="160" y="{top + index * size * 1.2:g}">{safe_text(line)}</tspan>' for index, line in enumerate(lines))
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180">'
        '<rect width="320" height="180" rx="18" fill="#176b5c"/>'
        f'<text fill="white" font-family="sans-serif" font-size="{size}" text-anchor="middle" dominant-baseline="central">{spans}</text></svg>'
    ).encode()


def h5p_library_for_activity(activity: dict) -> str:
    """Return the exact child library version accepted by QuestionSet."""

    activity_type = activity.get("type")
    if activity_type == "multiple-choice":
        return "H5P.MultiChoice 1.16"
    if activity_type == "true-false":
        return "H5P.TrueFalse 1.8"
    if activity_type == "fill-blanks":
        return "H5P.Blanks 1.14"
    if activity_type == "drag-text":
        return "H5P.DragText 1.10"
    if activity_type == "mark-words":
        return "H5P.MarkTheWords 1.11"
    if activity_type in {"matching", "classify", "ordering"}:
        return "H5P.DragQuestion 1.15"
    raise ValueError(f"Unsupported QuestionSet child: {activity_type}")


def safe_text(value: object, limit: int = 5000) -> str:
    return html.escape(str(value or "").strip()[:limit], quote=True)


AUDIO_PREFIXES = {
    "data:audio/ogg;base64,": ("audio/ogg", "ogg"),
    "data:audio/mpeg;base64,": ("audio/mpeg", "mp3"),
    "data:audio/wav;base64,": ("audio/wav", "wav"),
}


def audio_media(value: object) -> dict | None:
    """Validate a small audio data URL and return its MIME, extension and bytes."""

    text = str(value or "").strip()
    for prefix, (mime, extension) in AUDIO_PREFIXES.items():
        if not text.startswith(prefix):
            continue
        encoded = text[len(prefix):]
        if len(encoded) > ((MAX_AUDIO_BYTES + 2) * 4 // 3 + 8):
            return None
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            return None
        if not raw or len(raw) > MAX_AUDIO_BYTES:
            return None
        return {"mime": mime, "ext": extension, "raw": raw}
    return None


def clean_credit(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:200]


def activity_credits(activity: dict) -> list[str]:
    lines = []
    for child in activity.get("activities", []) if isinstance(activity.get("activities"), list) else []:
        lines += activity_credits(child)
    for card in activity.get("cards", []) if isinstance(activity.get("cards"), list) else []:
        for field in ("imageCredit", "audioCredit"):
            credit = clean_credit(card.get(field, ""))
            if credit:
                lines.append(f"{card.get('text') or card.get('front') or ''}: {credit}".strip(": "))
    for pair in activity.get("pairs", []) if isinstance(activity.get("pairs"), list) else []:
        for side in ("left", "right"):
            credit = clean_credit(pair.get(f"{side}ImageCredit", ""))
            if credit:
                lines.append(f"{pair.get(side) or side}: {credit}")
    for item in activity.get("items", []) if isinstance(activity.get("items"), list) else []:
        credit = clean_credit(item.get("imageCredit", ""))
        if credit:
            lines.append(f"{item.get('text') or ''}: {credit}".strip(": "))
    return list(dict.fromkeys(line for line in lines if line))


def valid_matching_image(value: str) -> bool:
    """Accept only client/server-optimized WebP data URLs below the cap."""

    prefix = "data:image/webp;base64,"
    if not value.startswith(prefix):
        return False
    encoded = value[len(prefix):]
    if len(encoded) > ((MAX_MATCHING_IMAGE_BYTES + 2) * 4 // 3 + 8):
        return False
    try:
        import base64

        decoded = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError):
        return False
    return 1 <= len(decoded) <= MAX_MATCHING_IMAGE_BYTES


LANGUAGES = ("es", "ca", "en")

H5P_TEXT: dict[str, dict[str, str]] = {
    "es": {
        "check": "Comprobar",
        "submit": "Enviar",
        "retryShort": "Reintentar",
        "retryLong": "Intentarlo de nuevo",
        "showSolution": "Mostrar solución",
        "matchingInstructions": "Arrastra cada tarjeta al recuadro situado junto a su pareja.",
        "correct": "Correcto.",
        "incorrect": "Prueba otra vez.",
        "tryHarder": "Sigue intentándolo.",
        "allCorrect": "¡Todo correcto!",
        "wellDone": "¡Correcto!",
        "scoreBar": "Has conseguido :num de :total puntos",
        "scoreAt": "Has conseguido @score de @total puntos",
        "a11yCheck": "Comprobar las respuestas.",
        "a11yCheckOne": "Comprobar la respuesta.",
        "a11yShowSolution": "Mostrar la solución.",
        "a11yRetry": "Reintentar la actividad.",
        "trueText": "Verdadero",
        "falseText": "Falso",
        "wrongAnswer": "Respuesta incorrecta",
        "correctAnswer": "Respuesta correcta",
        "tipLabel": "Mostrar pista",
        "tipAvailable": "Hay una pista disponible",
        "feedbackAvailable": "Hay comentarios disponibles",
        "readFeedback": "Leer comentarios",
        "shouldCheck": "Debía estar marcada",
        "shouldNotCheck": "No debía estar marcada",
        "noInput": "Responde antes de ver la solución",
        "submitAnswerButton": "Enviar respuesta",
        "confirmCheckHeader": "¿Terminar?",
        "confirmCheckBody": "¿Quieres comprobar la respuesta?",
        "confirmRetryHeader": "¿Reintentar?",
        "confirmRetryBody": "Se borrarán tus respuestas.",
        "cancel": "Cancelar",
        "memCardTurns": "Movimientos",
        "memTimeSpent": "Tiempo empleado",
        "memFeedback": "¡Muy bien!",
        "memClose": "Cerrar",
        "memLabel": "Juego de memoria. Encuentra las parejas.",
        "memInstructions": "Usa las flechas y espacio o enter para girar las cartas.",
        "memDone": "Has encontrado todas las parejas.",
        "memCardPrefix": "Carta %num de %total:",
        "memCardUnturned": "Sin girar. Pulsa para girar.",
        "memCardTurned": "Carta girada.",
        "memCardMatched": "Pareja encontrada.",
        "memCardMatchedA11y": "¡Las cartas coinciden!",
        "memCardNotMatchedA11y": "No coinciden. Prueba con otras cartas.",
        "position": "Posición",
        "notFilledOut": "Rellena todos los huecos para ver la solución",
        "answerIsCorrect": "«:ans» es correcto",
        "answerIsWrong": "«:ans» es incorrecto",
        "blankInput": "Hueco @num de @total",
        "checkingMode": "Comprobación",
        "solutionMode": "Solución",
        "fullText": "Texto completo",
        "clickableText": "Texto con palabras que se pueden marcar",
        "displaySolution": "La actividad muestra la solución.",
        "foundWords": "@found de @totalWords encontradas",
        "timeSpent": "Tiempo",
        "findWordsHeader": "Busca las palabras",
        "dropZoneIndex": "Hueco @index.",
        "emptyDropZone": "El hueco @index está vacío.",
        "containsDropZone": "El hueco @index contiene @draggable.",
        "ariaDraggable": "Elemento @index de @count.",
        "resetDropTitle": "Vaciar el hueco",
        "resetDropDescription": "¿Quieres vaciar este hueco?",
        "grabbed": "Has cogido el elemento.",
        "cancelledDragging": "Has soltado el elemento sin colocarlo.",
        "feedbackHeader": "Comentarios",
        "scoreExplanation": "Cada respuesta correcta suma 1 punto y cada respuesta incorrecta resta 1. La puntuación mínima es 0.",
        "scoreExplanationButton": "Mostrar cómo se puntúa",
        "fullscreen": "Pantalla completa",
        "exitFullscreen": "Salir de la pantalla completa",
        "grabbablePrefix": "Elemento {num} de {total}.",
        "grabbableSuffix": "Colocado en la zona {num}.",
        "dropzonePrefix": "Zona {num} de {total}.",
        "noDropzone": "Sin colocar.",
        "confirm": "Confirmar",
        "cardTurn": "Girar",
        "cardNext": "Siguiente",
        "cardPrev": "Anterior",
        "cardRight": "¡La sabía!",
        "cardWrong": "No la sabía",
        "cardRound": "Ronda @round",
        "cardsLeft": "Tarjetas pendientes: @number",
        "cardNextRound": "Ir a la ronda @round",
        "startOver": "Empezar de nuevo",
        "showSummary": "Ver el resumen",
        "summary": "Resumen",
        "summaryRight": "Tarjetas que sabías:",
        "summaryWrong": "Tarjetas que no sabías:",
        "summaryNotShown": "Tarjetas que no se han mostrado:",
        "summaryScore": "Puntuación total",
        "summaryCompleted": "Tarjetas aprendidas:",
        "summaryRounds": "Rondas completadas:",
        "summaryAllDone": "¡Muy bien! Has acertado las @cards tarjetas @max veces.",
        "cardProgress": "Tarjeta @card de @total",
        "cardFront": "Anverso de la tarjeta",
        "cardBack": "Reverso de la tarjeta",
        "audioNotSupported": "Tu navegador no puede reproducir este audio",
        "startOverHeader": "¿Empezar de nuevo?",
        "startOverBody": "Perderás todo el progreso. ¿Quieres empezar de nuevo?",
        "across": "Horizontales",
        "down": "Verticales",
        "acrossWord": "Horizontal",
        "downWord": "Vertical",
        "crosswordFailed": "No se ha podido generar el crucigrama.",
        "crosswordTooFew": "Se necesitan al menos dos palabras.",
        "crosswordProblems": "No se han podido colocar algunas palabras: @words",
        "extraClue": "Pista adicional",
        "crosswordGrid": "Cuadrícula del crucigrama. Usa las flechas para moverte y el teclado para escribir.",
        "column": "columna",
        "row": "fila",
        "empty": "Vacía",
        "resultFor": "Resultado de: @clue",
        "right": "Correcta",
        "wrong": "Incorrecta",
        "point": "punto",
        "solutionFor": "La solución de @clue es: @solution",
        "extraClueFor": "Abrir la pista adicional de @clue",
        "letterOf": "Letra @position de @length",
        "lettersWord": "Palabra de @length letras",
        "start": "Empezar",
        "finish": "Finalizar",
        "skipVideo": "Saltar el vídeo",
        "setProgress": "Actividad @current de @total",
        "setJump": "Actividad %d de %total",
        "setQuestion": "Actividad",
        "setUnanswered": "Sin responder",
        "setAnswered": "Respondida",
        "setCurrent": "Actividad actual",
        "setNavigation": "Actividades",
        "setInstruction": "Elige la actividad que quieres ver",
        "setResults": "Resultados del reto",
        "setDone": "Reto terminado",
        "setAmount": "@finals de @totals correctas",
        "setScore": "Has conseguido @finals de @totals puntos",
        "setScoreHeader": "Puntuación",
        "showSolutions": "Mostrar soluciones",
    },
    "ca": {
        "check": "Comprova",
        "submit": "Envia",
        "retryShort": "Reintenta",
        "retryLong": "Torna-ho a provar",
        "showSolution": "Mostra la solució",
        "matchingInstructions": "Arrossega cada targeta al requadre situat al costat de la seua parella.",
        "correct": "Correcte.",
        "incorrect": "Torna-ho a provar.",
        "tryHarder": "Segueix intentant-ho.",
        "allCorrect": "Tot correcte!",
        "wellDone": "Correcte!",
        "scoreBar": "Has aconseguit :num de :total punts",
        "scoreAt": "Has aconseguit @score de @total punts",
        "a11yCheck": "Comprova les respostes.",
        "a11yCheckOne": "Comprova la resposta.",
        "a11yShowSolution": "Mostra la solució.",
        "a11yRetry": "Reintenta l'activitat.",
        "trueText": "Veritable",
        "falseText": "Fals",
        "wrongAnswer": "Resposta incorrecta",
        "correctAnswer": "Resposta correcta",
        "tipLabel": "Mostra la pista",
        "tipAvailable": "Hi ha una pista disponible",
        "feedbackAvailable": "Hi ha comentaris disponibles",
        "readFeedback": "Llig els comentaris",
        "shouldCheck": "Havia d'estar marcada",
        "shouldNotCheck": "No havia d'estar marcada",
        "noInput": "Respon abans de vore la solució",
        "submitAnswerButton": "Envia la resposta",
        "confirmCheckHeader": "Acabar?",
        "confirmCheckBody": "Vols comprovar la resposta?",
        "confirmRetryHeader": "Reintentar?",
        "confirmRetryBody": "S'esborraran les teues respostes.",
        "cancel": "Cancel·la",
        "memCardTurns": "Moviments",
        "memTimeSpent": "Temps emprat",
        "memFeedback": "Molt bé!",
        "memClose": "Tanca",
        "memLabel": "Joc de memòria. Troba les parelles.",
        "memInstructions": "Usa les fletxes i espai o enter per girar les cartes.",
        "memDone": "Has trobat totes les parelles.",
        "memCardPrefix": "Carta %num de %total:",
        "memCardUnturned": "Sense girar. Prem per girar.",
        "memCardTurned": "Carta girada.",
        "memCardMatched": "Parella trobada.",
        "memCardMatchedA11y": "Les cartes coincideixen!",
        "memCardNotMatchedA11y": "No coincideixen. Prova amb altres cartes.",
        "position": "Posició",
        "notFilledOut": "Ompli tots els buits per a vore la solució",
        "answerIsCorrect": "«:ans» és correcte",
        "answerIsWrong": "«:ans» és incorrecte",
        "blankInput": "Buit @num de @total",
        "checkingMode": "Comprovació",
        "solutionMode": "Solució",
        "fullText": "Text complet",
        "clickableText": "Text amb paraules que es poden marcar",
        "displaySolution": "L'activitat mostra la solució.",
        "foundWords": "@found de @totalWords trobades",
        "timeSpent": "Temps",
        "findWordsHeader": "Busca les paraules",
        "dropZoneIndex": "Buit @index.",
        "emptyDropZone": "El buit @index no té cap paraula.",
        "containsDropZone": "El buit @index conté @draggable.",
        "ariaDraggable": "Element @index de @count.",
        "resetDropTitle": "Buidar el buit",
        "resetDropDescription": "Vols llevar la paraula d'este buit?",
        "grabbed": "Has agafat l'element.",
        "cancelledDragging": "Has soltat l'element sense col·locar-lo.",
        "feedbackHeader": "Comentaris",
        "scoreExplanation": "Cada resposta correcta suma 1 punt i cada resposta incorrecta en resta 1. La puntuació mínima és 0.",
        "scoreExplanationButton": "Mostra com es puntua",
        "fullscreen": "Pantalla completa",
        "exitFullscreen": "Ix de la pantalla completa",
        "grabbablePrefix": "Element {num} de {total}.",
        "grabbableSuffix": "Col·locat en la zona {num}.",
        "dropzonePrefix": "Zona {num} de {total}.",
        "noDropzone": "Sense col·locar.",
        "confirm": "Confirma",
        "cardTurn": "Gira",
        "cardNext": "Següent",
        "cardPrev": "Anterior",
        "cardRight": "La sabia!",
        "cardWrong": "No la sabia",
        "cardRound": "Ronda @round",
        "cardsLeft": "Targetes pendents: @number",
        "cardNextRound": "Ves a la ronda @round",
        "startOver": "Torna a començar",
        "showSummary": "Mostra el resum",
        "summary": "Resum",
        "summaryRight": "Targetes que sabies:",
        "summaryWrong": "Targetes que no sabies:",
        "summaryNotShown": "Targetes que no s'han mostrat:",
        "summaryScore": "Puntuació total",
        "summaryCompleted": "Targetes apreses:",
        "summaryRounds": "Rondes completades:",
        "summaryAllDone": "Molt bé! Has encertat les @cards targetes @max vegades.",
        "cardProgress": "Targeta @card de @total",
        "cardFront": "Anvers de la targeta",
        "cardBack": "Revers de la targeta",
        "audioNotSupported": "El teu navegador no pot reproduir este àudio",
        "startOverHeader": "Tornar a començar?",
        "startOverBody": "Perdràs tot el progrés. Vols tornar a començar?",
        "across": "Horitzontals",
        "down": "Verticals",
        "acrossWord": "Horitzontal",
        "downWord": "Vertical",
        "crosswordFailed": "No s'han pogut generar els mots encreuats.",
        "crosswordTooFew": "Calen almenys dos paraules.",
        "crosswordProblems": "No s'han pogut col·locar algunes paraules: @words",
        "extraClue": "Pista addicional",
        "crosswordGrid": "Graella dels mots encreuats. Usa les fletxes per a moure't i el teclat per a escriure.",
        "column": "columna",
        "row": "fila",
        "empty": "Buida",
        "resultFor": "Resultat de: @clue",
        "right": "Correcta",
        "wrong": "Incorrecta",
        "point": "punt",
        "solutionFor": "La solució de @clue és: @solution",
        "extraClueFor": "Obri la pista addicional de @clue",
        "letterOf": "Lletra @position de @length",
        "lettersWord": "Paraula de @length lletres",
        "start": "Comença",
        "finish": "Finalitza",
        "skipVideo": "Salta el vídeo",
        "setProgress": "Activitat @current de @total",
        "setJump": "Activitat %d de %total",
        "setQuestion": "Activitat",
        "setUnanswered": "Sense contestar",
        "setAnswered": "Contestada",
        "setCurrent": "Activitat actual",
        "setNavigation": "Activitats",
        "setInstruction": "Tria l'activitat que vols vore",
        "setResults": "Resultats del repte",
        "setDone": "Repte acabat",
        "setAmount": "@finals de @totals correctes",
        "setScore": "Has aconseguit @finals de @totals punts",
        "setScoreHeader": "Puntuació",
        "showSolutions": "Mostra les solucions",
    },
    "en": {
        "check": "Check",
        "submit": "Submit",
        "retryShort": "Retry",
        "retryLong": "Try again",
        "showSolution": "Show solution",
        "matchingInstructions": "Drag each card into the box beside its matching partner.",
        "correct": "Correct.",
        "incorrect": "Try again.",
        "tryHarder": "Keep trying.",
        "allCorrect": "All correct!",
        "wellDone": "Correct!",
        "scoreBar": "You got :num of :total points",
        "scoreAt": "You got @score of @total points",
        "a11yCheck": "Check the answers.",
        "a11yCheckOne": "Check the answer.",
        "a11yShowSolution": "Show the solution.",
        "a11yRetry": "Retry the activity.",
        "trueText": "True",
        "falseText": "False",
        "wrongAnswer": "Wrong answer",
        "correctAnswer": "Correct answer",
        "tipLabel": "Show tip",
        "tipAvailable": "A tip is available",
        "feedbackAvailable": "Feedback is available",
        "readFeedback": "Read feedback",
        "shouldCheck": "Should have been checked",
        "shouldNotCheck": "Should not have been checked",
        "noInput": "Answer before viewing the solution",
        "submitAnswerButton": "Submit answer",
        "confirmCheckHeader": "Finish?",
        "confirmCheckBody": "Do you want to check the answer?",
        "confirmRetryHeader": "Retry?",
        "confirmRetryBody": "Your answers will be deleted.",
        "cancel": "Cancel",
        "memCardTurns": "Moves",
        "memTimeSpent": "Time spent",
        "memFeedback": "Well done!",
        "memClose": "Close",
        "memLabel": "Memory game. Find the matching pairs.",
        "memInstructions": "Use the arrow keys and space or enter to turn the cards.",
        "memDone": "You found all the pairs.",
        "memCardPrefix": "Card %num of %total:",
        "memCardUnturned": "Not turned. Press to turn.",
        "memCardTurned": "Card turned.",
        "memCardMatched": "Pair found.",
        "memCardMatchedA11y": "The cards match!",
        "memCardNotMatchedA11y": "They do not match. Try other cards.",
        "position": "Position",
        "notFilledOut": "Fill in all the blanks to see the solution",
        "answerIsCorrect": "“:ans” is correct",
        "answerIsWrong": "“:ans” is wrong",
        "blankInput": "Blank @num of @total",
        "checkingMode": "Checking mode",
        "solutionMode": "Solution",
        "fullText": "Full text",
        "clickableText": "Text with words you can mark",
        "displaySolution": "The activity shows the solution.",
        "foundWords": "@found of @totalWords found",
        "timeSpent": "Time",
        "findWordsHeader": "Find the words",
        "dropZoneIndex": "Gap @index.",
        "emptyDropZone": "Gap @index is empty.",
        "containsDropZone": "Gap @index contains @draggable.",
        "ariaDraggable": "Item @index of @count.",
        "resetDropTitle": "Empty the gap",
        "resetDropDescription": "Do you want to empty this gap?",
        "grabbed": "Item picked up.",
        "cancelledDragging": "Item dropped without placing it.",
        "feedbackHeader": "Feedback",
        "scoreExplanation": "Each correct answer adds 1 point and each wrong answer takes 1 away. The lowest score is 0.",
        "scoreExplanationButton": "Show how the score works",
        "fullscreen": "Full screen",
        "exitFullscreen": "Exit full screen",
        "grabbablePrefix": "Item {num} of {total}.",
        "grabbableSuffix": "Placed in zone {num}.",
        "dropzonePrefix": "Zone {num} of {total}.",
        "noDropzone": "Not placed.",
        "confirm": "Confirm",
        "cardTurn": "Turn",
        "cardNext": "Next",
        "cardPrev": "Previous",
        "cardRight": "I knew it!",
        "cardWrong": "I didn't know it",
        "cardRound": "Round @round",
        "cardsLeft": "Cards left: @number",
        "cardNextRound": "Go to round @round",
        "startOver": "Start over",
        "showSummary": "Show the summary",
        "summary": "Summary",
        "summaryRight": "Cards you knew:",
        "summaryWrong": "Cards you didn't know:",
        "summaryNotShown": "Cards not shown:",
        "summaryScore": "Total score",
        "summaryCompleted": "Cards learned:",
        "summaryRounds": "Rounds completed:",
        "summaryAllDone": "Well done! You got all @cards cards right @max times.",
        "cardProgress": "Card @card of @total",
        "cardFront": "Front of the card",
        "cardBack": "Back of the card",
        "audioNotSupported": "Your browser cannot play this audio",
        "startOverHeader": "Start over?",
        "startOverBody": "You will lose all your progress. Do you want to start over?",
        "across": "Across",
        "down": "Down",
        "acrossWord": "Across",
        "downWord": "Down",
        "crosswordFailed": "The crossword could not be generated.",
        "crosswordTooFew": "At least two words are needed.",
        "crosswordProblems": "Some words could not be placed: @words",
        "extraClue": "Extra clue",
        "crosswordGrid": "Crossword grid. Use the arrow keys to move and the keyboard to type.",
        "column": "column",
        "row": "row",
        "empty": "Empty",
        "resultFor": "Result for: @clue",
        "right": "Correct",
        "wrong": "Wrong",
        "point": "point",
        "solutionFor": "The solution for @clue is: @solution",
        "extraClueFor": "Open the extra clue for @clue",
        "letterOf": "Letter @position of @length",
        "lettersWord": "@length-letter word",
        "start": "Start",
        "finish": "Finish",
        "skipVideo": "Skip the video",
        "setProgress": "Activity @current of @total",
        "setJump": "Activity %d of %total",
        "setQuestion": "Activity",
        "setUnanswered": "Not answered",
        "setAnswered": "Answered",
        "setCurrent": "Current activity",
        "setNavigation": "Activities",
        "setInstruction": "Choose the activity you want to see",
        "setResults": "Challenge results",
        "setDone": "Challenge finished",
        "setAmount": "@finals of @totals correct",
        "setScore": "You got @finals of @totals points",
        "setScoreHeader": "Score",
        "showSolutions": "Show solutions",
    },
}

# Formes valencianes que difereixen de la base catalana. H5P i Recursos només
# coneixen el codi «ca»: la variant es guarda a banda (language_variant).
VALENCIAN_TEXT = {
    **H5P_TEXT["ca"],
    "trueText": "Verdader",
    "tryHarder": "Continua intentant-ho.",
    "retryLong": "Torna-ho a intentar",
    "incorrect": "Torna-ho a intentar.",
    "memInstructions": "Usa les fletxes i espai o retorn per a girar les cartes.",
    "memCardUnturned": "Sense girar. Prem per a girar-la.",
    "memCardMatchedA11y": "Les cartes coincidixen!",
    "memCardNotMatchedA11y": "No coincidixen. Prova amb altres cartes.",
}


def activity_language(payload: dict) -> str:
    language = str(payload.get("language", "") or "").strip().lower()
    if language == "va":
        return "ca"
    return language if language in H5P_TEXT else "es"


def is_valencian(payload: dict) -> bool:
    values = (payload.get("language"), payload.get("language_variant"))
    return "va" in (str(value or "").strip().lower() for value in values)


def activity_text(activity: dict) -> dict[str, str]:
    """Return the H5P interface texts for the language of an activity."""

    language = activity_language(activity)
    return VALENCIAN_TEXT if language == "ca" and is_valencian(activity) else H5P_TEXT[language]


def confirm_dialogs(t: dict[str, str]) -> dict:
    return {
        "confirmCheck": {"header": t["confirmCheckHeader"], "body": t["confirmCheckBody"], "cancelLabel": t["cancel"], "confirmLabel": t["check"]},
        "confirmRetry": {"header": t["confirmRetryHeader"], "body": t["confirmRetryBody"], "cancelLabel": t["cancel"], "confirmLabel": t["retryShort"]},
    }


def drag_question_text(t: dict[str, str]) -> dict:
    return {
        "scoreBarLabel": t["scoreBar"], "a11yCheck": t["a11yCheck"], "a11yRetry": t["a11yRetry"],
        "scoreExplanation": t["scoreExplanation"], "scoreExplanationButtonLabel": t["scoreExplanationButton"],
        "localize": {"fullscreen": t["fullscreen"], "exitFullscreen": t["exitFullscreen"]},
        "grabbablePrefix": t["grabbablePrefix"], "grabbableSuffix": t["grabbableSuffix"],
        "dropzonePrefix": t["dropzonePrefix"], "noDropzone": t["noDropzone"],
        "tipLabel": t["tipLabel"], "tipAvailable": t["tipAvailable"], "feedbackHeader": t["feedbackHeader"],
        "correctAnswer": t["correctAnswer"], "wrongAnswer": t["wrongAnswer"],
    }


def shuffled(count: int, seed: object) -> list[int]:
    """Stable order for the player that never repeats the author's order."""

    order = list(range(count))
    random.Random(json.dumps(seed, sort_keys=True)).shuffle(order)
    return order[1:] + order[:1] if order == list(range(count)) else order


def sorting_content(activity: dict, t: dict[str, str]) -> dict:
    """Board for classify and ordering.

    H5P usa percentatges per a x/y, però em per a amplària/altura. Tot es
    calcula en píxels del tauler (1 em = 16) i es convertix al final.
    """

    items = activity["items"]
    categories = activity["categories"]
    ordering = activity["type"] == "ordering"
    board_width, margin, gap = 620, 12, 8
    card_width = 240 if ordering else 184
    lines = max(math.ceil(len(item["text"]) / (24 if ordering else 17)) for item in items)
    card_height = max(44, lines * 17 + 26) + (100 if any(item.get("image") for item in items) else 0)
    expected = [sum(1 for item in items if int(item["category"]) == index) for index in range(len(categories))]
    names = [f"{t['position']} {index + 1}" if ordering else category["name"] for index, category in enumerate(categories)]
    order = shuffled(len(items), items)
    cards: dict[int, tuple[int, int]] = {}
    zones = []
    if ordering:
        # Targetes a l'esquerra; a la dreta, cada posició amb el seu número.
        zone_height = max(1, *expected) * (card_height + 4) + 6
        for row, index in enumerate(order):
            cards[index] = (margin, margin + row * (card_height + gap))
        zones = [(358, margin + row * (zone_height + gap), 250, zone_height) for row in range(len(categories))]
    else:
        # Targetes en tres columnes a dalt; davall, una franja per categoria.
        for place, index in enumerate(order):
            cards[index] = (margin + (place % 3) * (card_width + 22), margin + (place // 3) * (card_height + gap))
        top = margin + math.ceil(len(items) / 3) * (card_height + gap) + 28
        zone_height = math.ceil(min(len(items), max(expected) + 1) / 3) * (card_height + 4) + 8
        zones = [(margin, top + row * (zone_height + 34), 596, zone_height) for row in range(len(categories))]
    board_height = max(310, margin + max(
        max(y + card_height for _, y in cards.values()),
        max(y + height for _, y, _, height in zones),
    ))

    def place(x: float, y: float, width: float, height: float) -> dict:
        return {"x": x / board_width * 100, "y": y / board_height * 100, "width": width / 16, "height": height / 16}

    def text(content: str) -> dict:
        return {"library": "H5P.AdvancedText 1.1", "params": {"text": f"<p>{content}</p>"}}

    elements = [{
        # H5P suma l'ansa, el farciment i la vora a la mida declarada.
        "type": text(matching_item_markup(item)), **place(*cards[index], card_width - 28, card_height - 14),
        "dropZones": [str(zone) for zone in range(len(categories))], "backgroundOpacity": 100, "multiple": False,
    } for index, item in enumerate(items)]
    if ordering:
        elements += [{
            "type": text(safe_text(name)), **place(262, y, 92, 28), "dropZones": [], "backgroundOpacity": 0,
        } for name, (_, y, _, _) in zip(names, zones)]
    # DragQuestion compara els identificadors com a text en el feedback i xAPI.
    drop_zones = [{
        "label": safe_text(name, 120), "showLabel": not ordering, **place(*zones[index]),
        "correctElements": [str(number) for number, item in enumerate(items) if int(item["category"]) == index],
        "single": ordering and max(expected) == 1, "autoAlign": True, "backgroundOpacity": 100,
        "tipsAndFeedback": {"tip": "", "feedbackOnCorrect": t["correct"], "feedbackOnIncorrect": t["incorrect"]},
    } for index, name in enumerate(names)]
    return {
        "scoreShow": t["check"], "submit": t["submit"], "tryAgain": t["retryShort"],
        "question": {
            "settings": {"questionTitle": safe_text(activity["question"]), "size": {"width": board_width, "height": board_height}},
            "task": {"elements": elements, "dropZones": drop_zones},
        },
        "behaviour": {"enableRetry": True, "enableCheckButton": True, "singlePoint": False, "applyPenalties": True, "enableScoreExplanation": True, "dropZoneHighlighting": "dragging", "enableFullScreen": False, "showTitle": True, "dragHandleVisibility": "always"},
        "overallFeedback": [{"from": 0, "to": 99, "feedback": t["tryHarder"]}, {"from": 100, "to": 100, "feedback": t["allCorrect"]}],
        **drag_question_text(t),
    }


def activity_content(activity: dict) -> dict:
    t = activity_text(activity)
    if activity.get("type") == "compound":
        questions = []
        for child in activity["activities"]:
            params = activity_content(child)
            params["contentName"] = safe_text(child["title"], 200)
            questions.append({
                "library": h5p_library_for_activity(child),
                "params": params,
                "subContentId": str(uuid.uuid4()),
            })
        return {
            "introPage": {"showIntroPage": False, "startButtonText": t["start"]},
            "progressType": "dots",
            "passPercentage": int(activity.get("passPercentage", 60)),
            "questions": questions,
            "texts": {
                "prevButton": t["cardPrev"], "previous": t["cardPrev"],
                "nextButton": t["cardNext"], "next": t["cardNext"],
                "finishButton": t["finish"], "submitButton": t["submit"],
                "textualProgress": t["setProgress"], "jumpToQuestion": t["setJump"],
                "questionLabel": t["setQuestion"], "readSpeakerProgress": t["setProgress"],
                "unansweredText": t["setUnanswered"], "answeredText": t["setAnswered"],
                "currentQuestionText": t["setCurrent"], "navigationLabel": t["setNavigation"],
                "questionSetInstruction": t["setInstruction"],
            },
            "disableBackwardsNavigation": False,
            "randomQuestions": bool(activity.get("randomQuestions", False)),
            "endGame": {
                "showResultPage": True, "message": t["setResults"],
                "noResultMessage": t["setDone"], "amountCorrect": t["setAmount"],
                "scoreBarLabel": t["setScore"],
                "scoreHeader": t["setScoreHeader"], "overallFeedback": [],
                "finishButtonText": t["finish"], "submitButtonText": t["submit"],
                "solutionButtonText": t["showSolutions"], "retryButtonText": t["retryShort"],
                "showSolutionButton": True, "showRetryButton": True, "showAnimations": False,
                "skipButtonText": t["skipVideo"],
            },
        }
    if activity.get("type") == "find-words":
        return {
            "taskDescription": safe_text(activity["question"]),
            "wordList": ",".join(activity["words"]),
            "behaviour": {
                "orientations": {"horizontal": True, "horizontalBack": True, "vertical": True, "verticalUp": True, "diagonal": True, "diagonalBack": True, "diagonalUp": True, "diagonalUpBack": True},
                "fillPool": "abcdefghijklmnopqrstuvwxyz" + "".join(sorted(set("".join(activity["words"])) - set("abcdefghijklmnopqrstuvwxyz"))),
                "preferOverlap": True,
                "showVocabulary": True,
                "enableShowSolution": True,
                "enableRetry": True,
            },
            "l10n": {
                "check": t["check"], "tryAgain": t["retryShort"], "showSolution": t["showSolution"],
                "found": t["foundWords"], "timeSpent": t["timeSpent"],
                "score": t["scoreBar"], "wordListHeader": t["findWordsHeader"],
            },
        }
    if activity.get("type") == "drag-text":
        return {
            "taskDescription": safe_text(activity["question"]),
            "textField": safe_text(activity["text"]),
            "distractors": "",
            "overallFeedback": [{"from": 0, "to": 99, "feedback": t["tryHarder"]}, {"from": 100, "to": 100, "feedback": t["allCorrect"]}],
            "checkAnswer": t["check"], "submitAnswer": t["submit"], "tryAgain": t["retryShort"], "showSolution": t["showSolution"],
            "dropZoneIndex": t["dropZoneIndex"], "empty": t["emptyDropZone"],
            "contains": t["containsDropZone"], "ariaDraggableIndex": t["ariaDraggable"],
            "tipLabel": t["tipLabel"],
            "correctText": t["wellDone"], "incorrectText": t["wrongAnswer"], "resetDropTitle": t["resetDropTitle"], "resetDropDescription": t["resetDropDescription"],
            "grabbed": t["grabbed"], "cancelledDragging": t["cancelledDragging"], "correctAnswer": t["correctAnswer"] + ":", "feedbackHeader": t["feedbackHeader"],
            "scoreBarLabel": t["scoreBar"], "a11yCheck": t["a11yCheck"], "a11yShowSolution": t["a11yShowSolution"], "a11yRetry": t["a11yRetry"],
            "behaviour": {"enableRetry": True, "enableSolutionsButton": True, "enableCheckButton": True, "applyPenalties": True},
        }
    if activity.get("type") == "mark-words":
        return {
            "taskDescription": safe_text(activity["question"]),
            "textField": text_with_breaks(activity["text"]),
            "overallFeedback": [{"from": 0, "to": 99, "feedback": t["tryHarder"]}, {"from": 100, "to": 100, "feedback": t["allCorrect"]}],
            "behaviour": {"enableRetry": True, "enableSolutionsButton": True, "enableCheckButton": True, "showScorePoints": True},
            "checkAnswerButton": t["check"], "submitAnswerButton": t["submit"], "tryAgainButton": t["retryShort"], "showSolutionButton": t["showSolution"],
            "correctAnswer": t["correctAnswer"], "incorrectAnswer": t["wrongAnswer"], "missedAnswer": t["shouldCheck"],
            "scoreBarLabel": t["scoreBar"], "a11yCheck": t["a11yCheck"], "a11yShowSolution": t["a11yShowSolution"], "a11yRetry": t["a11yRetry"],
            "a11yFullTextLabel": t["fullText"], "a11yClickableTextLabel": t["clickableText"],
            "a11ySolutionModeHeader": t["solutionMode"], "a11yCheckingHeader": t["checkingMode"],
            "displaySolutionDescription": t["displaySolution"],
        }
    if activity.get("type") == "dialog-cards":
        dialogs = []
        for index, card in enumerate(activity["cards"]):
            entry = {"text": safe_text(card["front"]), "answer": safe_text(card["back"])}
            media = audio_media(card.get("audio"))
            if media:
                entry["audio"] = [{"path": f"audio-{index}.{media['ext']}", "mime": media["mime"]}]
            dialogs.append(entry)
        return {
            "title": safe_text(activity["title"]), "description": safe_text(activity["question"]), "mode": "normal",
            "dialogs": dialogs,
            "behaviour": {"enableRetry": True, "disableBackwardsNavigation": False, "scaleTextNotCard": False, "randomCards": False, "maxProficiency": 5, "quickProgression": False},
            "answer": t["cardTurn"], "next": t["cardNext"], "prev": t["cardPrev"], "retry": t["retryShort"],
            "correctAnswer": t["cardRight"], "incorrectAnswer": t["cardWrong"], "round": t["cardRound"], "cardsLeft": t["cardsLeft"],
            "nextRound": t["cardNextRound"], "startOver": t["startOver"], "showSummary": t["showSummary"], "summary": t["summary"],
            "summaryCardsRight": t["summaryRight"], "summaryCardsWrong": t["summaryWrong"], "summaryCardsNotShown": t["summaryNotShown"],
            "summaryOverallScore": t["summaryScore"], "summaryCardsCompleted": t["summaryCompleted"], "summaryCompletedRounds": t["summaryRounds"],
            "summaryAllDone": t["summaryAllDone"], "progressText": t["cardProgress"], "cardFrontLabel": t["cardFront"], "cardBackLabel": t["cardBack"],
            "tipButtonLabel": t["tipLabel"], "audioNotSupported": t["audioNotSupported"],
            "confirmStartingOver": {"header": t["startOverHeader"], "body": t["startOverBody"], "cancelLabel": t["cancel"], "confirmLabel": t["startOver"]},
        }
    if activity.get("type") == "crossword":
        # La semàntica d'H5P declara «probematicWords», però el reproductor llig
        # «problematicWords». Sense les dos claus, si una paraula no encaixa,
        # l'activitat ix en blanc en lloc de dir quina és.
        return {
            "taskDescription": safe_text(activity["question"]),
            "words": [{"answer": safe_text(word["answer"]), "clue": safe_text(word["clue"])} for word in activity["words"]],
            "solutionWord": "",
            "overallFeedback": [{"from": 0, "to": 99, "feedback": t["tryHarder"]}, {"from": 100, "to": 100, "feedback": t["allCorrect"]}],
            "theme": {"backgroundColor": "#176b5c"},
            "behaviour": {"poolSize": 0, "enableInstantFeedback": False, "scoreWords": True, "applyPenalties": False, "enableRetry": True, "enableSolutionsButton": True, "keepCorrectAnswers": False, "addExtraMarkerForEmptyCells": True},
            "l10n": {"across": t["across"], "down": t["down"], "checkAnswer": t["check"], "submitAnswer": t["submit"], "tryAgain": t["retryShort"], "showSolution": t["showSolution"], "couldNotGenerateCrossword": t["crosswordFailed"], "couldNotGenerateCrosswordTooFewWords": t["crosswordTooFew"], "probematicWords": t["crosswordProblems"], "problematicWords": t["crosswordProblems"], "extraClue": t["extraClue"], "closeWindow": t["memClose"]},
            "a11y": {"crosswordGrid": t["crosswordGrid"], "column": t["column"], "row": t["row"], "across": t["acrossWord"], "down": t["downWord"], "empty": t["empty"], "resultFor": t["resultFor"], "correct": t["right"], "wrong": t["wrong"], "point": t["point"], "solutionFor": t["solutionFor"], "extraClueFor": t["extraClueFor"], "letterSevenOfNine": t["letterOf"], "lettersWord": t["lettersWord"], "check": t["a11yCheck"], "submitAndcheck": t["a11yCheck"], "showSolution": t["a11yShowSolution"], "retry": t["a11yRetry"], "yourResult": t["scoreBar"]},
        }
    if activity.get("type") == "fill-blanks":
        return {
            "text": f"<p>{safe_text(activity['question'])}</p>",
            "questions": [f"<p>{text_with_breaks(activity['text'])}</p>"],
            "overallFeedback": [{"from": 0, "to": 99, "feedback": t["tryHarder"]}, {"from": 100, "to": 100, "feedback": t["allCorrect"]}],
            "showSolutions": t["showSolution"], "tryAgain": t["retryLong"], "checkAnswer": t["check"], "submitAnswer": t["submit"],
            "answeredCorrectly": t["correctAnswer"], "answeredIncorrectly": t["wrongAnswer"], "solutionLabel": t["correctAnswer"] + ":",
            "inputLabel": t["blankInput"], "tipLabel": t["tipLabel"], "scoreBarLabel": t["scoreBar"],
            "behaviour": {"enableRetry": True, "enableSolutionsButton": True, "enableCheckButton": True, "caseSensitive": False, "showSolutionsRequiresInput": True, "autoCheck": False, "separateLines": False},
            "a11yCheck": t["a11yCheck"], "a11yShowSolution": t["a11yShowSolution"], "a11yRetry": t["a11yRetry"], "a11yHeader": t["a11yCheck"],
            "notFilledOut": t["notFilledOut"], "answerIsCorrect": t["answerIsCorrect"], "answerIsWrong": t["answerIsWrong"],
            "inputHasTipLabel": t["tipAvailable"], "a11yCheckingModeHeader": t["checkingMode"],
            **confirm_dialogs(t),
        }
    if activity.get("type") in {"classify", "ordering"}:
        return sorting_content(activity, t)
    if activity.get("type") == "matching":
        pairs = activity["pairs"]
        count = len(pairs)
        # H5P usa percentatges per a x/y, però em per a amplària/altura.
        # Reservem una columna per a cada etiqueta i una altra per a soltar.
        row_height = max(100, max(
            math.ceil(max(len(pair["left"]), len(pair["right"])) / 16) * 22
            + (110 if pair.get("leftImage") or pair.get("rightImage") else 24)
            for pair in pairs
        ))
        board_height = max(310, count * row_height + 24)
        order = list(range(count))
        random.Random(json.dumps(pairs, sort_keys=True)).shuffle(order)
        if order == list(range(count)):
            order = order[1:] + order[:1]
        rows = {pair_index: row for row, pair_index in enumerate(order)}
        elements = []
        drop_zones = []
        for index, pair in enumerate(pairs):
            top = (12 + index * row_height) / board_height * 100
            elements.append({"type": {"library": "H5P.AdvancedText 1.1", "params": {"text": f"<p>{matching_side_markup(pair, 'left')}</p>"}}, "x": 2, "y": top, "height": (row_height - 32) / 16, "width": 9.5, "dropZones": [str(zone) for zone in range(count)], "backgroundOpacity": 100, "multiple": False})
            drop_zones.append({"label": safe_text(pair["right"], 120), "showLabel": False, "x": 67, "y": (12 + rows[index] * row_height) / board_height * 100, "height": (row_height - 16) / 16, "width": 11.5, "correctElements": [str(index)], "single": True, "autoAlign": True, "backgroundOpacity": 100, "tipsAndFeedback": {"tip": "", "feedbackOnCorrect": t["correct"], "feedbackOnIncorrect": t["incorrect"]}})
        for index in order:
            elements.append({"type": {"library": "H5P.AdvancedText 1.1", "params": {"text": f"<p>{matching_side_markup(pairs[index], 'right')}</p>"}}, "x": 34, "y": (12 + rows[index] * row_height) / board_height * 100, "height": (row_height - 16) / 16, "width": 10.5, "dropZones": [], "backgroundOpacity": 0})
        return {
            "scoreShow": t["check"], "submit": t["submit"], "tryAgain": t["retryShort"],
            "question": {"settings": {"questionTitle": safe_text(activity["question"]) + "<br>" + t["matchingInstructions"], "size": {"width": 620, "height": board_height}}, "task": {"elements": elements, "dropZones": drop_zones}},
            "behaviour": {"enableRetry": True, "enableCheckButton": True, "singlePoint": False, "applyPenalties": True, "enableScoreExplanation": True, "dropZoneHighlighting": "dragging", "enableFullScreen": False, "showTitle": True, "dragHandleVisibility": "always"},
            "overallFeedback": [{"from": 0, "to": 99, "feedback": t["tryHarder"]}, {"from": 100, "to": 100, "feedback": t["allCorrect"]}],
            **drag_question_text(t),
        }
    if activity.get("type") == "memory":
        # MemoryGame descodifica imageAlt i després l'assigna a innerHTML: cal
        # escapar-lo dues vegades perquè el text de l'alumnat no siga mai HTML.
        cards = []
        for index, card in enumerate(activity["cards"]):
            entry = {"image": {"path": f"card-{index}.{'webp' if card.get('image') else 'svg'}", "mime": "image/webp" if card.get("image") else "image/svg+xml", "width": 320, "height": 180}, "imageAlt": html.escape(safe_text(card["text"], 120))}
            media = audio_media(card.get("audio"))
            if media:
                entry["audio"] = [{"path": f"audio-{index}.{media['ext']}", "mime": media["mime"]}]
            cards.append(entry)
        return {
            "cards": cards,
            "behaviour": {"useGrid": True, "allowRetry": True},
            "l10n": {
                "cardTurns": t["memCardTurns"], "timeSpent": t["memTimeSpent"], "feedback": t["memFeedback"],
                "tryAgain": t["retryShort"], "closeLabel": t["memClose"], "label": t["memLabel"],
                "labelInstructions": t["memInstructions"],
                "done": t["memDone"], "cardPrefix": t["memCardPrefix"],
                "cardUnturned": t["memCardUnturned"], "cardTurned": t["memCardTurned"],
                "cardMatched": t["memCardMatched"], "cardMatchedA11y": t["memCardMatchedA11y"],
                "cardNotMatchedA11y": t["memCardNotMatchedA11y"],
            },
        }
    if activity.get("type") == "true-false":
        return {
            "question": f"<p>{safe_text(activity['question'])}</p>",
            "correct": "true" if activity["correct"] else "false",
            "l10n": {
                "trueText": t["trueText"],
                "falseText": t["falseText"],
                "score": t["scoreAt"],
                "checkAnswer": t["check"],
                "submitAnswer": t["submit"],
                "showSolutionButton": t["showSolution"],
                "tryAgain": t["retryLong"],
                "wrongAnswerMessage": t["wrongAnswer"],
                "correctAnswerMessage": t["correctAnswer"],
                "scoreBarLabel": t["scoreBar"],
                "a11yCheck": t["a11yCheckOne"],
                "a11yShowSolution": t["a11yShowSolution"],
                "a11yRetry": t["a11yRetry"],
            },
            "behaviour": {
                "enableRetry": True,
                "enableSolutionsButton": True,
                "enableCheckButton": True,
                "autoCheck": False,
                "confirmCheckDialog": False,
                "confirmRetryDialog": False,
            },
            **confirm_dialogs(t),
        }
    answers = [
        {
            "text": f"<div>{safe_text(answer['text'])}</div>",
            "correct": bool(answer.get("correct")),
            "tipsAndFeedback": {"tip": "", "chosenFeedback": "", "notChosenFeedback": ""},
        }
        for answer in activity["answers"]
    ]
    return {
        "question": f"<p>{safe_text(activity['question'])}</p>",
        "answers": answers,
        "behaviour": {
            "enableRetry": True,
            "enableSolutionsButton": True,
            "enableCheckButton": True,
            "randomAnswers": True,
            "showSolutionsRequiresInput": True,
            "type": "auto",
            "singlePoint": True,
            "autoCheck": False,
            "passPercentage": 100,
            "showScorePoints": True,
        },
        "UI": {
            "showSolutionButton": t["showSolution"],
            "tryAgainButton": t["retryLong"],
            "checkAnswerButton": t["check"],
            "tipsLabel": t["tipLabel"],
            "scoreBarLabel": t["scoreBar"],
            "tipAvailable": t["tipAvailable"],
            "feedbackAvailable": t["feedbackAvailable"],
            "readFeedback": t["readFeedback"],
            "wrongAnswer": t["wrongAnswer"],
            "correctAnswer": t["correctAnswer"],
            "shouldCheck": t["shouldCheck"],
            "shouldNotCheck": t["shouldNotCheck"],
            "noInput": t["noInput"],
            "submitAnswerButton": t["submitAnswerButton"],
            "a11yCheck": t["a11yCheck"],
            "a11yShowSolution": t["a11yShowSolution"],
            "a11yRetry": t["a11yRetry"],
        },
        "overallFeedback": [
            {"from": 0, "to": 99, "feedback": t["tryHarder"]},
            {"from": 100, "to": 100, "feedback": t["wellDone"]},
        ],
        **confirm_dialogs(t),
    }


def content_files(activity: dict) -> dict[str, bytes]:
    """Files of the package that belong to the activity, without libraries."""

    if activity.get("type") == "compound":
        main_library = "H5P.QuestionSet"
        dependencies = [
            {"machineName": "H5P.QuestionSet", "majorVersion": 1, "minorVersion": 20},
            {"machineName": "FontAwesome", "majorVersion": 4, "minorVersion": 5},
            {"machineName": "H5P.Video", "majorVersion": 1, "minorVersion": 6},
            {"machineName": "H5P.JoubelUI", "majorVersion": 1, "minorVersion": 3},
        ]
        child_dependencies = {
            "multiple-choice": [
                ("H5P.MultiChoice", 1, 16), ("H5P.Question", 1, 5),
                ("H5P.Transition", 1, 0), ("H5P.FontIcons", 1, 0),
            ],
            "true-false": [("H5P.TrueFalse", 1, 8), ("H5P.Question", 1, 5), ("H5P.FontIcons", 1, 0)],
            "fill-blanks": [("H5P.Blanks", 1, 14), ("H5P.Question", 1, 5), ("H5P.TextUtilities", 1, 3)],
            "drag-text": [("H5P.DragText", 1, 10), ("jQuery.ui", 1, 10), ("H5P.Question", 1, 5)],
            "mark-words": [("H5P.MarkTheWords", 1, 11), ("H5P.Question", 1, 5)],
            "matching": [("H5P.DragQuestion", 1, 15), ("jQuery.ui", 1, 10), ("H5P.AdvancedText", 1, 1)],
            "classify": [("H5P.DragQuestion", 1, 15), ("jQuery.ui", 1, 10), ("H5P.AdvancedText", 1, 1)],
            "ordering": [("H5P.DragQuestion", 1, 15), ("jQuery.ui", 1, 10), ("H5P.AdvancedText", 1, 1)],
        }
        existing = {(item["machineName"], item["majorVersion"], item["minorVersion"]) for item in dependencies}
        for child in activity["activities"]:
            for machine_name, major, minor in child_dependencies[child["type"]]:
                key = (machine_name, major, minor)
                if key not in existing:
                    dependencies.append({"machineName": machine_name, "majorVersion": major, "minorVersion": minor})
                    existing.add(key)
        is_true_false = False
    elif activity.get("type") in {"matching", "classify", "ordering"}:
        main_library = "H5P.DragQuestion"
        dependencies = [
            {"machineName": "H5P.DragQuestion", "majorVersion": 1, "minorVersion": 15},
            {"machineName": "jQuery.ui", "majorVersion": 1, "minorVersion": 10},
            {"machineName": "H5P.AdvancedText", "majorVersion": 1, "minorVersion": 1},
            {"machineName": "H5P.Components", "majorVersion": 1, "minorVersion": 0},
            {"machineName": "H5P.JoubelUI", "majorVersion": 1, "minorVersion": 3},
            {"machineName": "H5P.Question", "majorVersion": 1, "minorVersion": 5},
            {"machineName": "FontAwesome", "majorVersion": 4, "minorVersion": 5},
        ]
        is_true_false = False
    elif activity.get("type") == "memory":
        main_library = "H5P.MemoryGame"
        dependencies = [
            {"machineName": "H5P.MemoryGame", "majorVersion": 1, "minorVersion": 3},
            {"machineName": "H5P.Timer", "majorVersion": 0, "minorVersion": 4},
            {"machineName": "H5P.Components", "majorVersion": 1, "minorVersion": 0},
            {"machineName": "FontAwesome", "majorVersion": 4, "minorVersion": 5},
        ]
        is_true_false = False
    elif activity.get("type") == "fill-blanks":
        main_library = "H5P.Blanks"
        dependencies = [
            {"machineName": "H5P.Blanks", "majorVersion": 1, "minorVersion": 14},
            {"machineName": "FontAwesome", "majorVersion": 4, "minorVersion": 5},
            {"machineName": "H5P.Question", "majorVersion": 1, "minorVersion": 5},
            {"machineName": "H5P.JoubelUI", "majorVersion": 1, "minorVersion": 3},
            {"machineName": "H5P.TextUtilities", "majorVersion": 1, "minorVersion": 3},
        ]
        is_true_false = False
    elif activity.get("type") == "find-words":
        main_library = "H5P.FindTheWords"
        dependencies = [
            {"machineName": "H5P.FindTheWords", "majorVersion": 1, "minorVersion": 4},
            {"machineName": "H5P.Timer", "majorVersion": 0, "minorVersion": 4},
            {"machineName": "H5P.JoubelUI", "majorVersion": 1, "minorVersion": 3},
            {"machineName": "FontAwesome", "majorVersion": 4, "minorVersion": 5},
        ]
        is_true_false = False
    elif activity.get("type") == "drag-text":
        main_library = "H5P.DragText"
        dependencies = [
            {"machineName": "H5P.DragText", "majorVersion": 1, "minorVersion": 10},
            {"machineName": "FontAwesome", "majorVersion": 4, "minorVersion": 5},
            {"machineName": "jQuery.ui", "majorVersion": 1, "minorVersion": 10},
            {"machineName": "H5P.JoubelUI", "majorVersion": 1, "minorVersion": 3},
            {"machineName": "H5P.Question", "majorVersion": 1, "minorVersion": 5},
            {"machineName": "H5P.Components", "majorVersion": 1, "minorVersion": 0},
        ]
        is_true_false = False
    elif activity.get("type") == "mark-words":
        main_library = "H5P.MarkTheWords"
        dependencies = [
            {"machineName": "H5P.MarkTheWords", "majorVersion": 1, "minorVersion": 11},
            {"machineName": "FontAwesome", "majorVersion": 4, "minorVersion": 5},
            {"machineName": "H5P.JoubelUI", "majorVersion": 1, "minorVersion": 3},
            {"machineName": "H5P.Question", "majorVersion": 1, "minorVersion": 5},
        ]
        is_true_false = False
    elif activity.get("type") == "dialog-cards":
        main_library = "H5P.Dialogcards"
        dependencies = [
            {"machineName": "H5P.Dialogcards", "majorVersion": 1, "minorVersion": 9},
            {"machineName": "FontAwesome", "majorVersion": 4, "minorVersion": 5},
            {"machineName": "H5P.JoubelUI", "majorVersion": 1, "minorVersion": 3},
            {"machineName": "H5P.Audio", "majorVersion": 1, "minorVersion": 5},
            {"machineName": "H5P.Components", "majorVersion": 1, "minorVersion": 0},
        ]
        is_true_false = False
    elif activity.get("type") == "crossword":
        main_library = "H5P.Crossword"
        dependencies = [
            {"machineName": "H5P.Crossword", "majorVersion": 0, "minorVersion": 7},
            {"machineName": "H5P.Question", "majorVersion": 1, "minorVersion": 5},
            {"machineName": "H5P.JoubelUI", "majorVersion": 1, "minorVersion": 3},
            {"machineName": "H5P.Image", "majorVersion": 1, "minorVersion": 1},
        ]
        is_true_false = False
    else:
        is_true_false = activity.get("type") == "true-false"
    if activity.get("type") not in {"compound", "memory", "matching", "classify", "ordering", "fill-blanks", "find-words", "drag-text", "mark-words", "dialog-cards", "crossword"}:
        main_library = "H5P.TrueFalse" if is_true_false else "H5P.MultiChoice"
        dependencies = [
            {"machineName": "H5P.TrueFalse", "majorVersion": 1, "minorVersion": 8},
            {"machineName": "FontAwesome", "majorVersion": 4, "minorVersion": 5},
            {"machineName": "H5P.JoubelUI", "majorVersion": 1, "minorVersion": 3},
            {"machineName": "H5P.Question", "majorVersion": 1, "minorVersion": 5},
            {"machineName": "H5P.FontIcons", "majorVersion": 1, "minorVersion": 0},
        ] if is_true_false else [
            {"machineName": "H5P.MultiChoice", "majorVersion": 1, "minorVersion": 16},
            {"machineName": "FontAwesome", "majorVersion": 4, "minorVersion": 5},
            {"machineName": "H5P.JoubelUI", "majorVersion": 1, "minorVersion": 3},
            {"machineName": "H5P.Question", "majorVersion": 1, "minorVersion": 5},
            {"machineName": "H5P.Transition", "majorVersion": 1, "minorVersion": 0},
            {"machineName": "H5P.FontIcons", "majorVersion": 1, "minorVersion": 0},
        ]
    h5p = {
        "title": activity["title"],
        "language": activity_language(activity),
        "mainLibrary": main_library,
        "embedTypes": ["div"],
        "license": "CC BY-SA",
        "licenseVersion": "4.0",
        "preloadedDependencies": dependencies,
    }
    files = {
        "h5p.json": json.dumps(h5p, ensure_ascii=False, indent=2).encode(),
        "content/content.json": json.dumps(activity_content(activity), ensure_ascii=False, indent=2).encode(),
    }
    if activity.get("type") in {"memory", "dialog-cards"}:
        for index, card in enumerate(activity["cards"]):
            if activity["type"] == "memory":
                if card.get("image"):
                    files[f"content/card-{index}.webp"] = base64.b64decode(card["image"].split(",", 1)[1])
                else:
                    files[f"content/card-{index}.svg"] = card_svg(str(card["text"])[:120])
            media = audio_media(card.get("audio"))
            if media:
                files[f"content/audio-{index}.{media['ext']}"] = media["raw"]
    credits = activity_credits(activity)
    if credits:
        files["content/CREDITS.txt"] = ("Créditos de los medios / Crèdits dels mitjans\n\n" + "\n".join(credits) + "\n").encode()
    return files


def package_files(activity: dict) -> dict[str, bytes]:
    files = content_files(activity)
    for path in LIBRARIES_DIR.rglob("*"):
        if path.is_file():
            files[str(path.relative_to(LIBRARIES_DIR))] = path.read_bytes()
    return files



def content_type_for(path: Path) -> str:
    return {
        ".html": "text/html; charset=utf-8",
        ".txt": "text/plain; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".js": "text/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".webmanifest": "application/manifest+json; charset=utf-8",
        ".xml": "application/xml; charset=utf-8",
        ".svg": "image/svg+xml",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
        ".ico": "image/x-icon",
        ".webp": "image/webp",
        ".mp4": "video/mp4",
        ".webm": "video/webm",
        ".woff": "font/woff",
        ".woff2": "font/woff2",
        ".ttf": "font/ttf",
        ".eot": "application/vnd.ms-fontobject",
        ".ogg": "audio/ogg",
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
    }.get(path.suffix, "application/octet-stream")

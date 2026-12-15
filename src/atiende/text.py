"""Text helpers: normalizing, tokenizing and light stemming for English and Spanish."""

from __future__ import annotations

import re
import unicodedata

_WORD = re.compile(r"[a-z0-9]+")

STOPWORDS_EN = frozenset(
    """a about above after again against all am an and any are as at be because been before being below
    between both but by can could did do does doing down during each few for from further had has have
    having he her here hers him his how i if in into is it its just me more most my no nor not now of off
    on once only or other our ours out over own same she should so some such than that the their them then
    there these they this those through to too under until up very was we were what when where which while
    who whom why will with would you your yours hi hello hey please thanks thank thx ok okay want wanted
    need get got im ive id dont cant wont youre much many tell know anything something also""".split()
)

STOPWORDS_ES = frozenset(
    """a al algo algun alguna algunas alguno algunos ante antes como con contra cual cuales cuando de del
    desde donde durante e el ella ellas ellos en entre era eran es esa esas ese eso esos esta estaba estan
    estar este esto estos fue fueron ha hacer han hasta hay la las le les lo los mas me mi mis mucho muy
    nada ni no nos nosotros o os otra otro para pero poco por porque que quien se sea ser si sin sobre son
    su sus tambien te tengo tiene tienen todo tu tus un una uno unos y ya yo hola buenas buenos dias tardes
    gracias favor quiero quisiera necesito puedo pueden podria saber cuanto cuanta cuantos cuantas""".split()
)

STOPWORDS = STOPWORDS_EN | STOPWORDS_ES

# Longest first, so "aciones" wins over "s". English and Spanish endings mixed: the same function
# runs on the docs and on the question, so it only has to be consistent, not correct.
_SUFFIXES = tuple(
    sorted(
        """aciones iciones amiento imiento aremos eremos iremos ieron ations acion icion ation mente
        ments aron amos emos imos aban ando iendo ness ment ings ing ian an en ed es os as s""".split(),
        key=len,
        reverse=True,
    )
)


def fold(text: str) -> str:
    """Lowercase and drop accents, so "Envío" and "envio" match."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def stem(word: str) -> str:
    """Strip one common English or Spanish ending, then final vowels."""
    if len(word) <= 3 or word.isdigit():
        return word
    if word.endswith("ies") and len(word) > 4:
        word = word[:-3] + "y"  # deliveries -> delivery
    else:
        for suffix in _SUFFIXES:
            if word.endswith(suffix) and len(word) - len(suffix) >= 3:
                word = word[: -len(suffix)]
                doubled = len(word) > 3 and word[-1] == word[-2] and word[-1] not in "aeiouls"
                if suffix in ("ing", "ed", "ings") and doubled:
                    word = word[:-1]  # shipping -> ship, stopped -> stop
                break
    while len(word) >= 4 and word[-1] in "aeo":
        word = word[:-1]  # domingo/domingos, coffee/coffees, take/taken
    return word


def tokens(text: str) -> list[str]:
    """All folded and stemmed words, stopwords included."""
    return [stem(w) for w in _WORD.findall(fold(text))]


def terms(text: str) -> list[str]:
    """Content words only: folded, stemmed, without stopwords. Order kept, duplicates kept."""
    return [stem(w) for w in _WORD.findall(fold(text)) if w not in STOPWORDS]


def detect_language(text: str) -> str:
    """Return "es" or "en" by counting stopwords of each language. English wins a tie."""
    words = _WORD.findall(fold(text))
    es = sum(1 for w in words if w in STOPWORDS_ES and w not in STOPWORDS_EN)
    en = sum(1 for w in words if w in STOPWORDS_EN and w not in STOPWORDS_ES)
    if es == en and any(ch in text for ch in "¿¡ñáéíóú"):
        return "es"
    return "es" if es > en else "en"


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<!\w)\+?\d[\d ()-]{6,}\d(?!\w)")
_CARD = re.compile(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)")


def redact(text: str) -> str:
    """Hide card numbers, emails and phone numbers before a question is stored."""
    text = _CARD.sub("[card]", text)
    text = _EMAIL.sub("[email]", text)
    return _PHONE.sub("[phone]", text)


def sentences(text: str) -> list[str]:
    """Split prose into sentences, keeping list items and short lines whole."""
    out: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        out.extend(
            part.strip() for part in re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡0-9])", line) if part.strip()
        )
    return out

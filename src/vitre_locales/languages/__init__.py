"""
Vitre Locales - Multi-language Catalog Aggregator
Loads per-language catalog modules and exposes unified CATALOG dictionary.
"""
from typing import Dict

from . import (
    ar, az, bs, cs, de, en, es, fa, fr, hi, hr, id, ja, ko, ky, nl, no, pl, pt, ro, ru, sk, sl, sq, sr, sv, th, tr, uz, zh
)

CATALOG: Dict[str, Dict[str, str]] = {
    "ar": ar.CATALOG,
    "az": az.CATALOG,
    "bs": bs.CATALOG,
    "cs": cs.CATALOG,
    "de": de.CATALOG,
    "en": en.CATALOG,
    "es": es.CATALOG,
    "fa": fa.CATALOG,
    "fr": fr.CATALOG,
    "hi": hi.CATALOG,
    "hr": hr.CATALOG,
    "id": id.CATALOG,
    "ja": ja.CATALOG,
    "ko": ko.CATALOG,
    "ky": ky.CATALOG,
    "nl": nl.CATALOG,
    "no": no.CATALOG,
    "pl": pl.CATALOG,
    "pt": pt.CATALOG,
    "ro": ro.CATALOG,
    "ru": ru.CATALOG,
    "sk": sk.CATALOG,
    "sl": sl.CATALOG,
    "sq": sq.CATALOG,
    "sr": sr.CATALOG,
    "sv": sv.CATALOG,
    "th": th.CATALOG,
    "tr": tr.CATALOG,
    "uz": uz.CATALOG,
    "zh": zh.CATALOG,
}

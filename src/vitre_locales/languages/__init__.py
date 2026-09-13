"""
Vitre Locales - Multi-language Catalog Aggregator
Loads per-language catalog modules and exposes unified CATALOG dictionary.
"""
from typing import Dict

from . import (
    ar, az, bs, cs, da, de, el, en, es, fa, fil, fr, hi, hr, hu, id, ja, ko, ky, la, nl, no, pl, pt, ro, ru, sk, sl, sq, sr, sv, th, tr, ur, uz, zh
)

CATALOG: Dict[str, Dict[str, str]] = {
    "ar": ar.CATALOG,
    "az": az.CATALOG,
    "bs": bs.CATALOG,
    "cs": cs.CATALOG,
    "da": da.CATALOG,
    "de": de.CATALOG,
    "el": el.CATALOG,
    "en": en.CATALOG,
    "es": es.CATALOG,
    "fa": fa.CATALOG,
    "fil": fil.CATALOG,
    "fr": fr.CATALOG,
    "hi": hi.CATALOG,
    "hr": hr.CATALOG,
    "hu": hu.CATALOG,
    "id": id.CATALOG,
    "ja": ja.CATALOG,
    "ko": ko.CATALOG,
    "ky": ky.CATALOG,
    "la": la.CATALOG,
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
    "ur": ur.CATALOG,
    "uz": uz.CATALOG,
    "zh": zh.CATALOG,
}

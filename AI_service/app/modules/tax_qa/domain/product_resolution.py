"""Resolve explicit product names/SKUs without paying a model to guess identity."""

import re
import unicodedata

ACCENTED = "àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ"
ASCII = "".join("d" if c == "đ" else unicodedata.normalize("NFD", c)[0] for c in ACCENTED)
STOP = set("anh chi em toi ben cua cho ve co la va thi the nao bao nhieu dung can them gi de xac dinh "
           "thue suat gtgt vat san pham mat hang loai nay do trong nuoc xuat khau mua ban ap "
           "dung hoi tra cuu khau tru tncn tndn doanh nghiep ho kinh doanh nam thang ngay".split())


def normalized(text: str) -> str:
    text = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", text))


def search_scope(question: str) -> dict:
    value = normalized(question)
    tokens = list(dict.fromkeys(t for t in value.split() if len(t) > 1 and t not in STOP))[:16]
    return {"search_text": value, "search_tokens": tokens, "limit": 21}


def should_search(question: str, *, pending=False) -> bool:
    return pending or bool(re.search(
        r"\b(thue|vat|gtgt|san pham|mat hang|sku|ma hang|ton kho|gia ban)\b", normalized(question))
        or re.search(r"\b[A-Za-z]+(?:[-_][A-Za-z0-9]+)+\b", question))


def refers_to_product(question: str) -> bool:
    return bool(re.search(r"\b(?:san pham|mat hang|loai hang|hang|loai) (?:nay|do|vua roi)\b",
                          normalized(question)))


def product_field_reply(question: str) -> bool:
    value = normalized(question)
    properties = r"\b(?:nguyen lieu|so che|che bien|pha san|dong chai|dong goi|thanh phan|duong|la tra|cong dung)\b"
    return (len(value) <= 600 and "?" not in question
            and not re.search(r"\b(?:thue|dang ky|ke khai)\b", value) and bool(re.search(properties, value)))


def references(product: dict) -> dict:
    return {"id": product["id"], "name": product["name"],
            "skus": [v["sku"] for v in product.get("variants", [])[:4] if v.get("sku")]}


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", unicodedata.normalize("NFC", text))


def _accented(word: str) -> bool:
    return normalized(word) != word.casefold()


def _runs(words: list[str], size: int) -> set[tuple[str, ...]]:
    return {tuple(words[i:i + size]) for i in range(len(words) - size + 1)}


def plausible_partial(question: str, product: dict) -> bool:
    """A product the ERP search found by one word fragment counts as named by the question only when the question
    has (spec 2026-11-16 §2; screenshot 15/11: "tính", "quý", "đóng", "siêu" matched water, biscuits and glasses):
    its SKU or full name; the first two words of its name, or any three, in a row; or one brand-like word of it
    written without accents in the name and in the question: 5+ characters or a letter Vietnamese has no use for
    (f, j, w, z), since short unaccented words are Vietnamese syllables ("tinh" in "tinh khiết"). Accents count
    when the question has them."""
    text = " " + normalized(question) + " "
    if any(" " + normalized(v.get("sku") or "") + " " in text for v in product.get("variants", []) if v.get("sku")):
        return True
    asked = _words(question)
    accented = any(_accented(w) for w in asked)
    fold = (lambda w: w.casefold()) if accented else normalized
    name = [fold(w) for w in _words(product.get("name") or "")]
    said = [fold(w) for w in asked]
    if len(name) >= 2 and (tuple(name[:2]) in _runs(said, 2) or _runs(name, 3) & _runs(said, 3)):
        return True
    if len(name) == 1 and name[0] in said:  # a one-word product ("Trà") named as is; "Tra cứu" is not it
        return True
    brands = {w.casefold() for w in _words(product.get("name") or "") if not _accented(w)
              and any(c.isalpha() for c in w) and (len(w) >= 5 or re.search(r"[fjwz]", w.casefold()))}
    return any(word.casefold() in brands and not _accented(word) for word in asked)


def resolve_candidates(question: str, candidates: list[dict]) -> tuple[list[dict], dict | None]:
    text = " " + normalized(question) + " "
    sku_hits, name_hits = [], []
    for product in candidates:
        if any(" " + normalized(v.get("sku", "")) + " " in text
               for v in product.get("variants", []) if v.get("sku")):
            sku_hits.append(product)
        name = normalized(product["name"])
        if len(name.split()) >= 2 and " " + name + " " in text:
            name_hits.append(product)
    # A SKU identifies a concrete record. For names, remove only a shorter
    # name embedded in another matched name, not a disjoint second mention.
    exact = sku_hits or [p for p in name_hits if not any(
        p["id"] != other["id"] and normalized(p["name"]) != normalized(other["name"])
        and " " + normalized(p["name"]) + " " in " " + normalized(other["name"]) + " "
        for other in name_hits)]
    if len(exact) == 1:
        return exact, {"status": "matched", "matched_by": "sku" if sku_hits else "name",
                       "products": [references(exact[0])], "candidates": []}
    possible = exact or [p for p in candidates if plausible_partial(question, p)]
    if possible:
        return [], {"status": "ambiguous", "matched_by": "name" if exact else "partial",
                    "products": [], "candidates": [references(p) for p in possible[:10]],
                    "more_candidates": len(possible) > 10}
    return [], None

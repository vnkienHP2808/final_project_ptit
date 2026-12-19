"""What the packaging says about a product: the ERP variants' attributes (product_variants.attributes), merged.

The seed puts the label there (thành phần, nồng độ cồn, giá trị dinh dưỡng, hàm lượng, chất liệu) next to the
pack size of each variant. It tells what the goods are; it is business data typed by the shop, never a legal source.
"""

import json

VALUE_LIMIT = 600  # characters of one value; an ingredient list is rarely longer
LABEL_LIMIT = 2000  # characters of the whole merged label, as JSON


def variant_label(variants) -> dict:
    """One dict for all variants: a key the variants share keeps its value, differing values are joined with " / "
    (pack sizes), a nested value (a nutrition table) keeps the first variant's."""
    if isinstance(variants, str):
        variants = json.loads(variants)
    values: dict[str, list] = {}
    for variant in variants or []:
        attributes = variant.get("attributes") if isinstance(variant, dict) else None
        if isinstance(attributes, str):
            attributes = json.loads(attributes)
        if not isinstance(attributes, dict):
            continue
        for key, value in attributes.items():
            if value in (None, "", [], {}):
                continue
            if isinstance(value, str):
                value = value[:VALUE_LIMIT]
            seen = values.setdefault(str(key)[:80], [])
            if value not in seen:
                seen.append(value)
    label = {}
    for key, seen in values.items():
        scalars = [v for v in seen if not isinstance(v, (dict, list))]
        label[key] = " / ".join(str(v) for v in scalars) if len(scalars) == len(seen) else seen[0]
    while label and len(json.dumps(label, ensure_ascii=False)) > LABEL_LIMIT:
        label.pop(next(reversed(label)))
    return label


def label_text(label: dict) -> str:
    """The label's words, one value per line, for checks that look for text the answer may repeat."""
    lines = []
    for key, value in label.items():
        if isinstance(value, dict):
            lines += [f"{key} {k}: {v}" for k, v in value.items()]
        else:
            lines.append(f"{key}: {value}")
    return "\n".join(lines)

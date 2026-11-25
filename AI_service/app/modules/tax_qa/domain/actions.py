"""Confirmed agent actions (spec 2026-11-21-agent-confirmed-actions): the kinds the agent may propose, their states
and how a card reads. Pure code shared by the store, the API, the agent node and the chat history. Card text is built
here from the ERP values captured at proposal time, never from what the model wrote."""

from datetime import datetime
from decimal import Decimal

PRODUCT_KIND = "set_product_tax_category"
PROFILE_KIND = "update_company_tax_profile"
KINDS = (PRODUCT_KIND, PROFILE_KIND)
PROFILE_FIELDS = ("business_type", "vat_method", "main_industry")
STATUSES = ("proposed", "expired", "dismissed", "superseded", "claimed", "applied", "stale", "failed",
            "undo_claimed", "undone")
# op -> outcome Java reports -> status the row takes (a failed or stale undo leaves the change applied)
OUTCOMES = {"apply": {"applied": "applied", "stale": "stale", "failed": "failed"},
            "undo": {"undone": "undone", "undo_stale": "applied", "undo_failed": "applied"}}

FIELD_LABELS = {"tax_category": "Loại thuế GTGT", "business_type": "Loại hình",
                "vat_method": "Phương pháp tính thuế GTGT", "main_industry": "Ngành nghề chính"}
# the same names as the company page's tax profile card (frontend tax-profile-card)
VALUE_LABELS = {
    "business_type": {"COMPANY": "Công ty TNHH, cổ phần", "SOLE_PROPRIETOR": "Doanh nghiệp tư nhân",
                      "HOUSEHOLD": "Hộ, cá nhân kinh doanh", "UNKNOWN": "Chưa khai"},
    "vat_method": {"DEDUCTION": "Khấu trừ", "DIRECT": "Trực tiếp trên doanh thu", "UNKNOWN": "Chưa khai"},
}
NOT_DECLARED = "Chưa khai"
FREE_TEXT_FIELDS = ("main_industry",)


class ActionNotFound(Exception):
    """No such proposal, or it belongs to someone else (both read as not found)."""


class ActionRefused(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def category_label(category: dict) -> str:
    if category.get("treatment") == "EXEMPT":
        text = "Không chịu thuế GTGT"
    else:
        text = f"GTGT {Decimal(str(category.get('rate') or 0)).normalize():f}%"
    return f"{text} ({category['code']})" if category.get("code") else text


def target_key(kind: str, target: dict) -> str:
    return f"product:{target['product_id']}" if kind == PRODUCT_KIND else f"company:{target['company_id']}"


def shown(field: str, value: object) -> str:
    if value in (None, ""):
        return NOT_DECLARED
    if field in FREE_TEXT_FIELDS:  # text the model chose: shown quoted, as data, never as the card's own wording
        return f"“{value}”"
    return VALUE_LABELS.get(field, {}).get(str(value), str(value))


def changes(kind: str, before: dict, after: dict) -> list[dict]:
    if kind == PRODUCT_KIND:
        return [{"field": "tax_category", "label": FIELD_LABELS["tax_category"], "before": before["label"],
                 "after": after["label"]}]
    return [{"field": f, "label": FIELD_LABELS[f], "before": shown(f, before.get(f)), "after": shown(f, after.get(f))}
            for f in PROFILE_FIELDS if f in after]


def title(kind: str, target: dict) -> str:
    if kind == PRODUCT_KIND:
        return f"Đổi loại thuế sản phẩm {target['product_name']}"
    return "Cập nhật hồ sơ thuế công ty"


def shown_status(row: dict, now: datetime) -> str:
    return "expired" if row["status"] == "proposed" and row["expires_at"] <= now else row["status"]


def iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def action_card(row: dict, now: datetime) -> dict:
    """What the user sees and confirms. Datetimes as ISO strings: the card also travels in stream events."""
    return {"id": str(row["id"]), "label": row["label"], "kind": row["kind"],
            "title": title(row["kind"], row["target"]),
            "changes": changes(row["kind"], row["before"], row["after"]), "evidence": list(row["evidence"]),
            "status": shown_status(row, now), "expires_at": iso(row["expires_at"]),
            "undo_until": iso(row["undo_until"]), "result_detail": row.get("result_detail")}

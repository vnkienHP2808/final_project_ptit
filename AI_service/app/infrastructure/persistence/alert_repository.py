"""Luồng 2 storage (spec 2026-11-19-tax-alert-scan §3.3, §3.5): tax_alerts, tax_alert_citations, alert_feedback and the
category mappings of tax_rules. AI database only; the ERP database is never written."""

import json
from datetime import date
from decimal import Decimal

from sqlalchemy import func, or_, select

from app.infrastructure.persistence.models import AlertFeedback, TaxAlert, TaxAlertCitation, TaxRule, utcnow
from app.modules.tax_alert.application.ports import AlertNotFound, AlertNotOpen
from app.modules.tax_alert.domain.rules import FeedbackState

RESOLVED = {"confirm": "confirmed", "dismiss": "dismissed", "override": "overridden"}


def plain(value):
    """input_snapshot is JSONB: decimals and datetimes as text."""
    return json.loads(json.dumps(value, ensure_ascii=False, default=str))


def as_dict(alert: TaxAlert, citations: list[TaxAlertCitation] | None = None) -> dict:
    snapshot = alert.input_snapshot or {}
    return {"id": alert.id, "product_id": alert.product_id, "product_name": snapshot.get("name"),
            "category": snapshot.get("category"), "current_tax_category_id": alert.current_tax_category_id,
            "current_rate": None if alert.current_rate is None else float(alert.current_rate),
            "current_treatment": snapshot.get("treatment"),
            "suggested_rate": None if alert.suggested_rate is None else float(alert.suggested_rate),
            "suggested_treatment": snapshot.get("suggested_treatment"),
            "suggested_tax_category_id": alert.suggested_tax_category_id, "severity": alert.severity,
            "source": alert.source, "rule_code": snapshot.get("rule_code"), "confidence": alert.confidence,
            "reasoning": alert.reasoning, "legal_basis": alert.legal_basis or [], "status": alert.status,
            "job_id": alert.job_id, "first_detected_at": alert.first_detected_at.isoformat(),
            "last_detected_at": alert.last_detected_at.isoformat(),
            "resolved_at": alert.resolved_at.isoformat() if alert.resolved_at else None,
            **({"citations": [{"chunk_id": c.chunk_id, "quote": c.quote} for c in citations]}
               if citations is not None else {})}


class SqlAlchemyAlertStore:
    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory

    async def latest_feedback(self, product_ids: list[int]) -> dict[int, FeedbackState]:
        """The accountant's latest answer per product, with the product version the alert was raised on."""
        async with self.session_factory() as session:
            rows = (await session.execute(
                select(TaxAlert.product_id, AlertFeedback.action, TaxAlert.product_updated_at)
                .join(TaxAlert, TaxAlert.id == AlertFeedback.alert_id)
                .where(TaxAlert.product_id.in_(product_ids))
                .order_by(AlertFeedback.created_at.desc()))).all()
        out: dict[int, FeedbackState] = {}
        for product_id, action, updated_at in rows:
            out.setdefault(product_id, FeedbackState(action=action, product_updated_at=updated_at))
        return out

    async def category_mappings(self, on_date: date) -> list[dict]:
        async with self.session_factory() as session:
            rules = (await session.scalars(
                select(TaxRule).where(
                    TaxRule.rule_type == "category_mapping", TaxRule.is_active.is_(True),
                    TaxRule.category_id.is_not(None),
                    or_(TaxRule.effective_from.is_(None), TaxRule.effective_from <= on_date),
                    or_(TaxRule.effective_to.is_(None), TaxRule.effective_to > on_date))
                .order_by(TaxRule.priority, TaxRule.id))).all()
        return [{"category_id": r.category_id, "allowed_rates": list(r.allowed_rates or []),
                 "legal_document_id": r.legal_document_id} for r in rules]

    async def save_scan(self, job_id: str | None, decided_ids: list[int], findings: list[dict]) -> dict:
        """§3.3: an open alert with the same fingerprint is seen again; a new one is created; an open alert of a decided
        product that this scan did not raise again is stale (the product changed, or it is now right)."""
        created = updated = stale = 0
        now = utcnow()
        async with self.session_factory() as session:
            open_alerts = (await session.scalars(
                select(TaxAlert).where(TaxAlert.status == "open", TaxAlert.product_id.in_(decided_ids)))).all() \
                if decided_ids else []
            by_key = {(a.product_id, a.input_fingerprint): a for a in open_alerts}
            raised = set()
            for f in findings:
                product = f["product"]
                key = (product["id"], f["fingerprint"])
                raised.add(key)
                if key in by_key:
                    alert = by_key[key]
                    alert.last_detected_at, alert.job_id, alert.severity = now, job_id, f["severity"]
                    alert.confidence = f["confidence"]
                    updated += 1
                    continue
                alert = TaxAlert(
                    product_id=product["id"], current_tax_category_id=product.get("tax_category_id"),
                    suggested_rate=None if f["suggested_rate"] is None else Decimal(f["suggested_rate"]),
                    current_rate=None if product.get("rate") is None else Decimal(product["rate"]),
                    product_updated_at=product.get("updated_at"), input_fingerprint=f["fingerprint"],
                    input_snapshot=plain({**product, "suggested_treatment": f["suggested_treatment"],
                                          "rule_code": f["rule_code"], "on_date": f["on_date"]}),
                    severity=f["severity"], confidence=f["confidence"], source=f["source"],
                    legal_basis=plain(f["legal_basis"]), reasoning=f["reasoning"], status="open", job_id=job_id,
                    first_detected_at=now, last_detected_at=now)
                session.add(alert)
                await session.flush()
                # One citation row per clause (uq_tax_alert_citations): the model may quote the same clause twice,
                # and a duplicate would roll back the whole scan. legal_basis keeps every quote as given.
                cited = set()
                for basis in f["legal_basis"]:
                    chunk_id = basis.get("chunk_id")
                    if chunk_id and chunk_id not in cited:
                        cited.add(chunk_id)
                        session.add(TaxAlertCitation(alert_id=alert.id, chunk_id=chunk_id, quote=basis["quote"]))
                created += 1
            for key, alert in by_key.items():
                if key not in raised:
                    alert.status, alert.resolved_at = "stale", now
                    stale += 1
            await session.commit()
        return {"alerts_created": created, "alerts_updated": updated, "alerts_stale": stale}

    async def list_alerts(self, status: str | None, severity: str | None, product_id: int | None, offset: int,
                          limit: int) -> tuple[list[dict], int]:
        filters = [c for c in (TaxAlert.status == status if status else None,
                               TaxAlert.severity == severity if severity else None,
                               TaxAlert.product_id == product_id if product_id else None) if c is not None]
        async with self.session_factory() as session:
            total = await session.scalar(select(func.count()).select_from(TaxAlert).where(*filters))
            alerts = (await session.scalars(
                select(TaxAlert).where(*filters)
                .order_by((TaxAlert.severity == "high").desc(), (TaxAlert.severity == "low").asc(),
                          TaxAlert.last_detected_at.desc(), TaxAlert.id)
                .offset(offset).limit(limit))).all()
        return [as_dict(a) for a in alerts], int(total or 0)

    async def get_alert(self, alert_id: str) -> dict:
        async with self.session_factory() as session:
            alert = await session.get(TaxAlert, alert_id)
            if alert is None:
                raise AlertNotFound(alert_id)
            citations = (await session.scalars(
                select(TaxAlertCitation).where(TaxAlertCitation.alert_id == alert_id))).all()
            return as_dict(alert, list(citations))

    async def resolve(self, alert_id: str, action: str, chosen_tax_category_id: int | None, reason: str | None,
                      user_id: int | None, suggested_tax_category_id: int | None) -> dict:
        """Record the accountant's answer and close the alert (only an open one)."""
        async with self.session_factory() as session:
            alert = await session.get(TaxAlert, alert_id, with_for_update=True)
            if alert is None:
                raise AlertNotFound(alert_id)
            if alert.status != "open":
                raise AlertNotOpen(alert.status)
            session.add(AlertFeedback(alert_id=alert_id, action=action, chosen_tax_category_id=chosen_tax_category_id,
                                      reason=reason, user_id=user_id))
            alert.status, alert.resolved_at = RESOLVED[action], utcnow()
            if suggested_tax_category_id is not None:
                alert.suggested_tax_category_id = suggested_tax_category_id
            await session.commit()
            return as_dict(alert)

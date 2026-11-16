"""db/backfill_invoice_item_cost.py replays the stock ledger with the platform's moving weighted average."""

import importlib.util
from decimal import Decimal
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "db" / "backfill_invoice_item_cost.py"
spec = importlib.util.spec_from_file_location("backfill_invoice_item_cost", SCRIPT)
backfill = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backfill)


class Cursor:
    """Answers the queries replay() runs, in order."""

    def __init__(self, answers):
        self.answers, self.result = list(answers), None

    def execute(self, sql, params=None):
        self.result = self.answers.pop(0)

    def fetchall(self):
        return self.result

    def fetchone(self):
        return self.result[0] if self.result else None


def test_sales_take_the_average_at_their_time_and_a_return_comes_back_at_its_sale_cost():
    d = Decimal
    cursor = Cursor([
        [(1, 7, d("100")), (2, 7, d("130"))],                      # purchase cost per (order, variant)
        [(7, d("100")), (7, d("130"))],                            # completed purchases in date order
        [(7, d("130")), (8, d("55"))],                             # current cost prices
        [(1,)],                                                    # original_invoice_item_id column exists
        [(11, 50, 7, None), (12, 51, 7, None), (13, 52, 7, 11), (14, 53, 8, None)],  # invoice lines
        [(7, "IN", d("10"), "OPENING", None),                      # opening stock, no cost
         (7, "OUT", d("-4"), "INVOICE", 50),                       # sold at the first purchase's cost (assumed)
         (7, "IN", d("10"), "PURCHASE_ORDER", 1),                  # 6 x 100 + 10 x 100 -> 100
         (7, "IN", d("8"), "PURCHASE_ORDER", 2),                   # (16 x 100 + 8 x 130) / 24 = 110
         (7, "OUT", d("-6"), "INVOICE", 51),                       # sold at 110
         (7, "RETURN", d("2"), "INVOICE", 52),                     # returns line 11: back at 100
         (8, "OUT", d("-1"), "INVOICE", 53)],                      # never purchased: its cost price
    ])
    costs, counts = backfill.replay(cursor)
    assert costs == {11: d("100"), 12: d("110.00"), 13: d("100"), 14: d("55")}
    assert counts["opening_cost_assumed"] == 1 and counts["opening_from_cost_price"] == 1
    assert counts["sales"] == 3 and counts["returns"] == 1 and counts["invoice_lines_without_movement"] == 0


def test_the_average_after_inward_matches_the_platform_formula():
    assert backfill.inward(Decimal(0), None, Decimal(5), Decimal("12.345")) == Decimal("12.35")
    assert backfill.inward(Decimal(16), Decimal(100), Decimal(8), Decimal(130)) == Decimal("110.00")

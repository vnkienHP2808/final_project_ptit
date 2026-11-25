package com.smallbizmanager.backend.util;

import java.math.BigDecimal;
import java.math.RoundingMode;

public final class InventoryCostCalculator {

    private InventoryCostCalculator() {
    }

    public static BigDecimal averageAfterInward(
            BigDecimal stockBefore,
            BigDecimal costBefore,
            BigDecimal qtyIn,
            BigDecimal valueIn) {

        BigDecimal oldStock = stockBefore != null ? stockBefore : BigDecimal.ZERO;
        BigDecimal oldCost = costBefore != null ? costBefore : BigDecimal.ZERO;
        BigDecimal inQty = qtyIn != null ? qtyIn : BigDecimal.ZERO;
        BigDecimal inValue = valueIn != null ? valueIn : BigDecimal.ZERO;

        if (inQty.signum() <= 0) {
            return oldCost.setScale(2, RoundingMode.HALF_UP);
        }

        if (oldStock.signum() <= 0) {
            return inValue.divide(inQty, 2, RoundingMode.HALF_UP);
        }

        BigDecimal newStock = oldStock.add(inQty);
        return oldStock.multiply(oldCost)
                .add(inValue)
                .divide(newStock, 2, RoundingMode.HALF_UP);
    }
}

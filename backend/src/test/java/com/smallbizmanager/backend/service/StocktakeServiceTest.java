package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Optional;
import java.util.function.Function;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.dto.request.CreateStocktakeRequest;
import com.smallbizmanager.backend.entity.Stocktake;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.entity.Warehouse;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.*;
import com.smallbizmanager.backend.util.CodeGenerator;

@ExtendWith(MockitoExtension.class)
class StocktakeServiceTest {
    @Mock StocktakeRepository stocktakes;
    @Mock WarehouseRepository warehouses;
    @Mock UserRepository users;
    @Mock CodeGenerator codes;
    @Mock ProductVariantRepository variants;
    @Mock StocktakeItemRepository items;
    @Mock StockMovementRepository movements;

    StocktakeService service;

    @BeforeEach
    void setUp() {
        // Máy chủ UTC vẫn đang ngày 01/11; Việt Nam đã là 00:10 ngày 02/11.
        Clock serverClock = Clock.fixed(Instant.parse("2026-11-01T17:10:00Z"), ZoneOffset.UTC);
        service = new StocktakeService(stocktakes, warehouses, users, codes, variants, items, movements, serverClock);
    }

    @Test
    void acceptsTodayInVietnamEvenWhenTheServerIsStillYesterday() {
        Warehouse warehouse = new Warehouse();
        warehouse.setId(1L);
        warehouse.setName("Kho chính");
        User user = new User();
        user.setFullName("Chủ doanh nghiệp");
        when(warehouses.findById(1L)).thenReturn(Optional.of(warehouse));
        when(users.findById(1L)).thenReturn(Optional.of(user));
        when(codes.nextCode(anyString(), org.mockito.ArgumentMatchers.<Function<Long, String>>any(), any(), any()))
                .thenReturn("KK_20261102_001");
        when(stocktakes.save(any(Stocktake.class))).thenAnswer(invocation -> invocation.getArgument(0));
        when(variants.findByIsDeletedFalse()).thenReturn(List.of());
        when(items.saveAll(any())).thenReturn(List.of());

        var result = service.createStocktake(new CreateStocktakeRequest(1L, LocalDate.of(2026, 11, 2), null), 1L);
        assertEquals(LocalDate.of(2026, 11, 2), result.stocktakeResponse().stocktakeDate());
    }

    @Test
    void stillRejectsTomorrowInVietnam() {
        var error = assertThrows(AppException.class, () -> service.createStocktake(
                new CreateStocktakeRequest(1L, LocalDate.of(2026, 11, 3), null), 1L));
        assertEquals("DATE_NOT_ACCEPTABLE", error.getCode());
        verifyNoInteractions(stocktakes, warehouses, users, codes, variants, items, movements);
    }
}

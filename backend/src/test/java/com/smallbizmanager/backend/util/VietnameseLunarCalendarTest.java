package com.smallbizmanager.backend.util;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.time.LocalDate;

import org.junit.jupiter.api.Test;

class VietnameseLunarCalendarTest {

    @Test
    void tet_cacNam_dungLichVietNam() {
        assertEquals(LocalDate.of(2025, 1, 29), VietnameseLunarCalendar.toSolar(2025, 1, 1));
        assertEquals(LocalDate.of(2026, 2, 17), VietnameseLunarCalendar.toSolar(2026, 1, 1));
        assertEquals(LocalDate.of(2027, 2, 6), VietnameseLunarCalendar.toSolar(2027, 1, 1));
        assertEquals(LocalDate.of(2028, 1, 26), VietnameseLunarCalendar.toSolar(2028, 1, 1));
        assertEquals(LocalDate.of(2029, 2, 13), VietnameseLunarCalendar.toSolar(2029, 1, 1));
    }

    @Test
    void tet_cacNamLechLichTrungQuoc_dungGioVietNam() {
        // Tết Việt Nam 17/02/2007; lịch Trung Quốc (GMT+8) là 18/02/2007
        assertEquals(LocalDate.of(2007, 2, 17), VietnameseLunarCalendar.toSolar(2007, 1, 1));
        // Tết Việt Nam 02/02/2030; lịch Trung Quốc (GMT+8) là 03/02/2030
        assertEquals(LocalDate.of(2030, 2, 2), VietnameseLunarCalendar.toSolar(2030, 1, 1));
    }

    @Test
    void gioTo_cacNam_dungLichVietNam() {
        assertEquals(LocalDate.of(2024, 4, 18), VietnameseLunarCalendar.toSolar(2024, 3, 10));
        assertEquals(LocalDate.of(2025, 4, 7), VietnameseLunarCalendar.toSolar(2025, 3, 10));
        assertEquals(LocalDate.of(2026, 4, 26), VietnameseLunarCalendar.toSolar(2026, 3, 10));
    }

    @Test
    void doiNguocDuongLich_veAmLich() {
        VietnameseLunarCalendar.LunarDate lunar = VietnameseLunarCalendar.toLunar(LocalDate.of(2026, 2, 17));
        assertEquals(1, lunar.day());
        assertEquals(1, lunar.month());
        assertEquals(2026, lunar.year());
        assertFalse(lunar.leap());
    }
}

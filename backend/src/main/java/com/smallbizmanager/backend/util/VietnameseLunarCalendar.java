package com.smallbizmanager.backend.util;

import java.time.LocalDate;

// Đổi ngày âm–dương theo lịch Việt Nam, múi giờ UTC+7.
// Dùng thuật toán của Hồ Ngọc Đức (được dùng phổ biến trong các app lịch VN),
// khác với lịch Trung Quốc ở vài năm hiếm do chênh múi giờ (VD Tết 2007:
// Việt Nam 17/02, Trung Quốc 18/02).
public final class VietnameseLunarCalendar {

    private static final double SYNODIC_MONTH = 29.530588853;
    private static final double PI = Math.PI;
    // Việt Nam UTC+7
    private static final double TIME_ZONE = 7.0;

    private VietnameseLunarCalendar() {
    }

    // ngày âm lịch; leap = tháng nhuận
    public record LunarDate(int day, int month, int year, boolean leap) {
    }

    // đổi ngày âm lịch sang dương lịch (tháng thường, không nhuận)
    public static LocalDate toSolar(int lunarYear, int lunarMonth, int lunarDay) {
        int[] solar = convertLunarToSolar(lunarDay, lunarMonth, lunarYear, 0);
        if (solar[0] == 0) {
            throw new IllegalArgumentException(
                    "Ngày âm lịch không hợp lệ: %d/%d/%d".formatted(lunarDay, lunarMonth, lunarYear));
        }
        return LocalDate.of(solar[2], solar[1], solar[0]);
    }

    // đổi ngày dương lịch sang âm lịch
    public static LunarDate toLunar(LocalDate date) {
        int[] lunar = convertSolarToLunar(date.getDayOfMonth(), date.getMonthValue(), date.getYear());
        return new LunarDate(lunar[0], lunar[1], lunar[2], lunar[3] != 0);
    }

    private static int[] convertSolarToLunar(int day, int month, int year) {
        int dayNumber = jdFromDate(day, month, year);
        int k = (int) Math.floor((dayNumber - 2415021.076998695) / SYNODIC_MONTH);
        int monthStart = getNewMoonDay(k + 1);
        if (monthStart > dayNumber) {
            monthStart = getNewMoonDay(k);
        }
        int a11 = getLunarMonth11(year);
        int b11 = a11;
        int lunarYear;
        if (a11 >= monthStart) {
            lunarYear = year;
            a11 = getLunarMonth11(year - 1);
        } else {
            lunarYear = year + 1;
            b11 = getLunarMonth11(year + 1);
        }
        int lunarDay = dayNumber - monthStart + 1;
        int diff = (int) Math.floor((monthStart - a11) / 29);
        int lunarLeap = 0;
        int lunarMonth = diff + 11;
        if (b11 - a11 > 365) {
            int leapMonthDiff = getLeapMonthOffset(a11);
            if (diff >= leapMonthDiff) {
                lunarMonth = diff + 10;
                if (diff == leapMonthDiff) {
                    lunarLeap = 1;
                }
            }
        }
        if (lunarMonth > 12) {
            lunarMonth -= 12;
        }
        if (lunarMonth >= 11 && diff < 4) {
            lunarYear -= 1;
        }
        return new int[] { lunarDay, lunarMonth, lunarYear, lunarLeap };
    }

    private static int[] convertLunarToSolar(int lunarDay, int lunarMonth, int lunarYear, int lunarLeap) {
        int a11;
        int b11;
        if (lunarMonth < 11) {
            a11 = getLunarMonth11(lunarYear - 1);
            b11 = getLunarMonth11(lunarYear);
        } else {
            a11 = getLunarMonth11(lunarYear);
            b11 = getLunarMonth11(lunarYear + 1);
        }
        int k = (int) Math.floor((a11 - 2415021.076998695) / SYNODIC_MONTH + 0.5);
        int off = lunarMonth - 11;
        if (off < 0) {
            off += 12;
        }
        if (b11 - a11 > 365) {
            int leapOff = getLeapMonthOffset(a11);
            int leapMonth = leapOff - 2;
            if (leapMonth < 0) {
                leapMonth += 12;
            }
            if (lunarLeap != 0 && lunarMonth != leapMonth) {
                return new int[] { 0, 0, 0 };
            } else if (lunarLeap != 0 || off >= leapOff) {
                off += 1;
            }
        }
        int monthStart = getNewMoonDay(k + off);
        return jdToDate(monthStart + lunarDay - 1);
    }

    // ngày đầu tháng 11 âm lịch của năm dương lịch yy
    private static int getLunarMonth11(int year) {
        int off = jdFromDate(31, 12, year) - 2415021;
        int k = (int) Math.floor(off / SYNODIC_MONTH);
        int newMoon = getNewMoonDay(k);
        int sunLong = getSunLongitude(newMoon);
        if (sunLong >= 9) {
            newMoon = getNewMoonDay(k - 1);
        }
        return newMoon;
    }

    private static int getLeapMonthOffset(int a11) {
        int k = (int) Math.floor((a11 - 2415021.076998695) / SYNODIC_MONTH + 0.5);
        int last = 0;
        int i = 1;
        int arc = getSunLongitude(getNewMoonDay(k + i));
        do {
            last = arc;
            i++;
            arc = getSunLongitude(getNewMoonDay(k + i));
        } while (arc != last && i < 14);
        return i - 1;
    }

    private static int getNewMoonDay(int k) {
        return (int) Math.floor(newMoon(k) + 0.5 + TIME_ZONE / 24);
    }

    private static int getSunLongitude(int dayNumber) {
        return (int) Math.floor(sunLongitude(dayNumber - 0.5 - TIME_ZONE / 24) / PI * 6);
    }

    // ngày sóc (new moon) thứ k tính từ 1900
    private static double newMoon(int k) {
        double t = k / 1236.85;
        double t2 = t * t;
        double t3 = t2 * t;
        double dr = PI / 180;

        double jd1 = 2415020.75933 + SYNODIC_MONTH * k
                + 0.0001178 * t2 - 0.000000155 * t3
                + 0.00033 * Math.sin((166.56 + 132.87 * t - 0.009173 * t2) * dr);
        double m = 359.2242 + 29.10535608 * k - 0.0000333 * t2 - 0.00000347 * t3;
        double mpr = 306.0253 + 385.81691806 * k + 0.0107306 * t2 + 0.00001236 * t3;
        double f = 21.2964 + 390.67050646 * k - 0.0016528 * t2 - 0.00000239 * t3;
        double c1 = (0.1734 - 0.000393 * t) * Math.sin(m * dr)
                + 0.0021 * Math.sin(2 * dr * m);
        c1 -= 0.4068 * Math.sin(mpr * dr) + 0.0161 * Math.sin(dr * 2 * mpr);
        c1 -= 0.0004 * Math.sin(dr * 3 * mpr);
        c1 += 0.0104 * Math.sin(dr * 2 * f) - 0.0051 * Math.sin(dr * (m + mpr));
        c1 -= 0.0074 * Math.sin(dr * (m - mpr)) + 0.0004 * Math.sin(dr * (2 * f + m));
        c1 -= 0.0004 * Math.sin(dr * (2 * f - m)) - 0.0006 * Math.sin(dr * (2 * f + mpr));
        c1 += 0.0010 * Math.sin(dr * (2 * f - mpr)) + 0.0005 * Math.sin(dr * (2 * mpr + m));

        double deltaT;
        if (t < -11) {
            deltaT = 0.001 + 0.000839 * t + 0.0002261 * t2 - 0.00000845 * t3 - 0.000000081 * t * t3;
        } else {
            deltaT = -0.000278 + 0.000265 * t + 0.000262 * t2;
        }
        return jd1 + c1 - deltaT;
    }

    // kinh độ mặt trời tại ngày Julius jdn
    private static double sunLongitude(double jdn) {
        double t = (jdn - 2451545.0) / 36525;
        double t2 = t * t;
        double dr = PI / 180;
        double m = 357.52910 + 35999.05030 * t - 0.0001559 * t2 - 0.00000048 * t * t2;
        double l0 = 280.46645 + 36000.76983 * t + 0.0003032 * t2;
        double dl = (1.914600 - 0.004817 * t - 0.000014 * t2) * Math.sin(dr * m);
        dl += (0.019993 - 0.000101 * t) * Math.sin(dr * 2 * m) + 0.000290 * Math.sin(dr * 3 * m);
        double l = l0 + dl;
        l *= dr;
        l -= PI * 2 * Math.floor(l / (PI * 2));
        return l;
    }

    // ngày Julius -> ngày dương lịch
    private static int jdFromDate(int day, int month, int year) {
        int a = (14 - month) / 12;
        int y = year + 4800 - a;
        int m = month + 12 * a - 3;
        int jd = day + (153 * m + 2) / 5 + 365 * y + y / 4 - y / 100 + y / 400 - 32045;
        if (jd < 2299161) {
            jd = day + (153 * m + 2) / 5 + 365 * y + y / 4 - 32083;
        }
        return jd;
    }

    // ngày Julius -> [ngày, tháng, năm] dương lịch
    private static int[] jdToDate(int jd) {
        int a;
        int b;
        int c;
        if (jd > 2299160) {
            a = jd + 32044;
            b = (4 * a + 3) / 146097;
            c = a - (146097 * b) / 4;
        } else {
            b = 0;
            c = jd + 32082;
        }
        int d = (4 * c + 3) / 1461;
        int e = c - (1461 * d) / 4;
        int m = (5 * e + 2) / 153;
        int day = e - (153 * m + 2) / 5 + 1;
        int month = m + 3 - 12 * (m / 10);
        int year = 100 * b + d - 4800 + m / 10;
        return new int[] { day, month, year };
    }
}

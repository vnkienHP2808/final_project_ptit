package com.smallbizmanager.backend.config;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;

// Container chạy giờ UTC: LocalDate.now() từ 0 giờ đến 7 giờ sáng ở Việt Nam vẫn là hôm qua, nên phiếu nhập ghi ngày hôm nay
// bị báo "ngày tương lai" (09/12). "Hôm nay", "tháng này" phải lấy theo BusinessClockConfig.ZONE hoặc businessClock.
class BusinessDateUsageTest {

    private static final List<String> SERVER_TIME =
            List.of("LocalDate.now()", "YearMonth.now()", "LocalDateTime.now()", "LocalTime.now()");

    @Test
    void todayIsTheDateInVietnamEverywhere() throws IOException {
        try (Stream<Path> files = Files.walk(Path.of("src/main/java"))) {
            List<String> found = files.filter(file -> file.toString().endsWith(".java"))
                    .filter(file -> SERVER_TIME.stream().anyMatch(read(file)::contains))
                    .map(file -> file.getFileName().toString())
                    .sorted()
                    .toList();
            assertThat(found).isEmpty();
        }
    }

    private static String read(Path file) {
        try {
            return Files.readString(file);
        } catch (IOException e) {
            throw new IllegalStateException(file.toString(), e);
        }
    }
}

package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.api.io.TempDir;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.dto.response.AttendanceAutoImportResponse;

@ExtendWith(MockitoExtension.class)
class AttendanceInboxWatcherTest {

    @Mock
    AttendanceService attendanceService;

    @TempDir
    Path tempDir;

    private AttendanceAutoImportResponse resp(String filename, String status) {
        return new AttendanceAutoImportResponse(filename, "2026-09", 2, 0, status, status);
    }

    @Test
    void scan_fileHopLe_chuyenProcessedKemBaoCao() throws Exception {
        Files.writeString(tempDir.resolve("may_2026-09.csv"), "Ma NV;Ngay\nNV-01;2026-09-01\n");
        when(attendanceService.importFile(eq("may_2026-09.csv"), any()))
                .thenReturn(resp("may_2026-09.csv", "IMPORTED"));
        AttendanceInboxWatcher watcher =
                new AttendanceInboxWatcher(attendanceService, tempDir.toString(), true);
        List<AttendanceAutoImportResponse> results = watcher.scanNow();
        assertEquals(1, results.size());
        assertEquals("IMPORTED", results.get(0).status());
        assertTrue(Files.notExists(tempDir.resolve("may_2026-09.csv")));
        try (var processed = Files.list(tempDir.resolve("processed"))) {
            List<String> names = processed.map(p -> p.getFileName().toString()).toList();
            assertTrue(names.stream().anyMatch(n -> n.endsWith("may_2026-09.csv")));
            assertTrue(names.stream().anyMatch(n -> n.endsWith("may_2026-09.csv.report.txt")));
        }
    }

    @Test
    void scan_fileLoi_chuyenError() throws Exception {
        Files.writeString(tempDir.resolve("hong_2026-09.csv"), "x\n");
        when(attendanceService.importFile(eq("hong_2026-09.csv"), any()))
                .thenReturn(resp("hong_2026-09.csv", "FAILED"));
        AttendanceInboxWatcher watcher =
                new AttendanceInboxWatcher(attendanceService, tempDir.toString(), true);
        List<AttendanceAutoImportResponse> results = watcher.scanNow();
        assertEquals(1, results.size());
        try (var error = Files.list(tempDir.resolve("error"))) {
            assertEquals(2, error.toList().size());
        }
    }

    @Test
    void scan_tatJob_boQuaFile() throws Exception {
        Path file = tempDir.resolve("may_2026-09.csv");
        Files.writeString(file, "Ma NV;Ngay\n");
        AttendanceInboxWatcher watcher =
                new AttendanceInboxWatcher(attendanceService, tempDir.toString(), false);
        assertTrue(watcher.scanNow().isEmpty());
        assertTrue(Files.exists(file));
    }

    @Test
    void scan_boQuaDuoiMoRongLa() throws Exception {
        Files.writeString(tempDir.resolve("ghichu.pdf"), "hello");
        AttendanceInboxWatcher watcher =
                new AttendanceInboxWatcher(attendanceService, tempDir.toString(), true);
        assertTrue(watcher.scanNow().isEmpty());
        assertTrue(Files.exists(tempDir.resolve("ghichu.pdf")));
    }
}

package com.smallbizmanager.backend.service;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import com.smallbizmanager.backend.dto.response.AttendanceAutoImportResponse;

import lombok.extern.slf4j.Slf4j;

// Job tự động: máy/phần mềm chấm công nhả file vào inbox là hệ thống tự quét
// + nhập, không cần ai bấm upload. Upsert theo (NV, ngày) nên quét trùng an toàn.
@Component
@Slf4j
public class AttendanceInboxWatcher {

    private final AttendanceService attendanceService;
    private final Path inboxDir;
    private final boolean enabled;

    public AttendanceInboxWatcher(
            AttendanceService attendanceService,
            @Value("${attendance.inbox:./attendance-inbox}") String inboxDir,
            @Value("${attendance.enabled:true}") boolean enabled) {
        this.attendanceService = attendanceService;
        this.inboxDir = Path.of(inboxDir);
        this.enabled = enabled;
    }

    @Scheduled(
            initialDelayString = "${attendance.initial-delay-ms:30000}",
            fixedDelayString = "${attendance.poll-interval-ms:300000}")
    public void scheduledScan() {
        List<AttendanceAutoImportResponse> results = scanNow();
        if (!results.isEmpty()) {
            log.info("Quét inbox chấm công: {} file", results.size());
        }
    }

    public List<AttendanceAutoImportResponse> scanNow() {
        List<AttendanceAutoImportResponse> results = new ArrayList<>();
        if (!enabled) {
            return results;
        }
        try {
            Path processedDir = inboxDir.resolve("processed");
            Path errorDir = inboxDir.resolve("error");
            Path rawDir = inboxDir.resolve("raw");
            Path rawProcessedDir = rawDir.resolve("processed");
            Path rawErrorDir = rawDir.resolve("error");
            Files.createDirectories(inboxDir);
            Files.createDirectories(processedDir);
            Files.createDirectories(errorDir);
            Files.createDirectories(rawDir);
            Files.createDirectories(rawProcessedDir);
            Files.createDirectories(rawErrorDir);
            List<Path> files = listImportFiles(inboxDir);
            files.sort(Comparator.comparing(p -> p.getFileName().toString()));
            for (Path file : files) {
                results.add(processFile(file, processedDir, errorDir, false));
            }
            List<Path> rawFiles = listImportFiles(rawDir);
            rawFiles.sort(Comparator.comparing(p -> p.getFileName().toString()));
            for (Path file : rawFiles) {
                results.add(processFile(file, rawProcessedDir, rawErrorDir, true));
            }
        } catch (IOException e) {
            log.error("Không quét được inbox chấm công {}", inboxDir, e);
        }
        return results;
    }

    private List<Path> listImportFiles(Path dir) throws IOException {
        List<Path> files = new ArrayList<>();
        try (DirectoryStream<Path> stream = Files.newDirectoryStream(dir,
                p -> {
                    if (!Files.isRegularFile(p)) {
                        return false;
                    }
                    String name = p.getFileName().toString().toLowerCase();
                    return name.endsWith(".xlsx") || name.endsWith(".xls")
                            || name.endsWith(".csv") || name.endsWith(".txt");
                })) {
            stream.forEach(files::add);
        }
        return files;
    }

    private AttendanceAutoImportResponse processFile(Path file, Path processedDir, Path errorDir,
            boolean isRaw) {
        String filename = file.getFileName().toString();
        try {
            // file đang được máy ghi dở thì để lần quét sau
            long size1 = Files.size(file);
            Thread.sleep(2000);
            if (Files.size(file) != size1) {
                return new AttendanceAutoImportResponse(filename, null, 0, 0,
                        "SKIPPED", "File đang được ghi, để lần quét sau");
            }
        } catch (IOException | InterruptedException e) {
            Thread.currentThread().interrupt();
            return new AttendanceAutoImportResponse(filename, null, 0, 0, "SKIPPED", "Không đọc được file");
        }
        AttendanceAutoImportResponse result;
        try (InputStream in = Files.newInputStream(file)) {
            result = isRaw
                    ? attendanceService.importRawFile(filename, in)
                    : attendanceService.importFile(filename, in);
        } catch (IOException e) {
            result = new AttendanceAutoImportResponse(filename, null, 0, 0, "FAILED", "Không đọc được file");
        }
        moveToArchive(file, filename, result, "FAILED".equals(result.status()) ? errorDir : processedDir);
        log.info("Auto-import {}: {} (nhập {}, lỗi {})",
                filename, result.status(), result.importedCount(), result.skippedCount());
        return result;
    }

    private void moveToArchive(Path file, String filename, AttendanceAutoImportResponse result, Path targetDir) {
        try {
            String stamped = LocalDateTime.now().format(DateTimeFormatter.ofPattern("yyyyMMddHHmmss"))
                    + "_" + filename;
            Files.move(file, targetDir.resolve(stamped), StandardCopyOption.REPLACE_EXISTING);
            String report = "File: %s%nKỳ công: %s%nKết quả: %s%nNhập thành công: %d%nDòng lỗi: %d%nChi tiết: %s%n"
                    .formatted(filename, result.month(), result.status(),
                            result.importedCount(), result.skippedCount(), result.message());
            Files.writeString(targetDir.resolve(stamped + ".report.txt"), report);
        } catch (IOException e) {
            log.error("Không chuyển được file {} sang {}", filename, targetDir, e);
        }
    }
}

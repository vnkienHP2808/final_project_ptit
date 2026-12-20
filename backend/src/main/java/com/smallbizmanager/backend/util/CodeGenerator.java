package com.smallbizmanager.backend.util;

import java.time.Duration;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Supplier;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

import com.smallbizmanager.backend.config.BusinessClockConfig;
import com.smallbizmanager.backend.exception.AppException;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

// incr nguyên tử, check trùng, trùng 10 lần liên tiếp thì đồng bộ sequence theo max DB, thử tiếp tới 50 lần, fail -> 500
@Component
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@Slf4j
public class CodeGenerator {

    static int MAX_ATTEMPTS = 50;
    static int SYNC_AFTER_COLLISIONS = 10;

    StringRedisTemplate stringRedisTemplate;

    public String nextCode(String seqKey, String prefix,
            Supplier<Integer> maxCodeInDb, Predicate<String> existsByCode) {
        return nextCode(seqKey, seq -> prefix + String.format("%05d", seq), maxCodeInDb, existsByCode);
    }

    public String nextCode(String seqKey, Function<Long, String> formatter,
            Supplier<Integer> maxCodeInDb, Predicate<String> existsByCode) {
        boolean synced = false;
        for (int attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
            Long seq = stringRedisTemplate.opsForValue().increment(seqKey);
            String code = formatter.apply(seq);
            if (!existsByCode.test(code)) {
                return code;
            }
            if (!synced && attempt + 1 >= SYNC_AFTER_COLLISIONS) {
                syncSequence(seqKey, maxCodeInDb);
                synced = true;
            }
        }
        throw new AppException("CODE_GENERATION_FAILED", "Không sinh được mã, vui lòng thử lại", HttpStatus.INTERNAL_SERVER_ERROR);
    }

    // prefix theo ngày PCYYYYMMDDXXX
    public String nextCodeWithDatePrefix(String baseKey, String prefixPattern, Function<String, Integer> maxCodeInDb, Predicate<String> existsByCode) {
        String datePrefix = LocalDate.now(BusinessClockConfig.ZONE).format(DateTimeFormatter.BASIC_ISO_DATE);
        String seqKey = baseKey + ":" + datePrefix;

        String cleanPrefix = prefixPattern.replace("_", "");
        String likePattern = cleanPrefix + datePrefix + "%";

        stringRedisTemplate.expire(seqKey, Duration.ofHours(24));

        String prefix = cleanPrefix + datePrefix;
        return nextCode(seqKey, prefix, () -> maxCodeInDb.apply(likePattern), existsByCode);
    }

    private void syncSequence(String seqKey, Supplier<Integer> maxCodeInDb) {
        try {
            Integer max = maxCodeInDb.get();
            if (max == null) {
                return;
            }
            long current = 0;
            try {
                String raw = stringRedisTemplate.opsForValue().get(seqKey);
                current = raw == null ? 0 : Long.parseLong(raw);
            } catch (NumberFormatException ignored) {
            }
            if (max > current) {
                stringRedisTemplate.opsForValue().set(seqKey, String.valueOf(max));
            }
        } catch (Exception ex) {
            log.warn("Không đồng bộ được sequence {}: {}", seqKey, ex.getMessage());
        }
    }
}

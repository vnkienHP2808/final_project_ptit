package com.smallbizmanager.backend.config;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.env.YamlPropertySourceLoader;
import org.springframework.core.env.StandardEnvironment;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.unit.DataSize;

// Văn bản luật tải qua proxy /api/ai/documents: trang Tài liệu luật và AI (LEGAL_UPLOAD_MAX_BYTES) nhận tới 20 MB
class UploadLimitTest {

    @Test
    void springAcceptsTheLargestLegalDocument() throws Exception {
        StandardEnvironment env = new StandardEnvironment();
        new YamlPropertySourceLoader().load("application", new ClassPathResource("application.yaml"))
                .forEach(env.getPropertySources()::addLast);
        Binder binder = Binder.get(env);

        DataSize file = binder.bind("spring.servlet.multipart.max-file-size", DataSize.class).get();
        DataSize request = binder.bind("spring.servlet.multipart.max-request-size", DataSize.class).get();

        assertThat(file).isGreaterThanOrEqualTo(DataSize.ofMegabytes(20));
        // phần còn lại của form (số hiệu, tên, quan hệ...) nằm cùng request với file
        assertThat(request).isGreaterThan(file);
    }
}

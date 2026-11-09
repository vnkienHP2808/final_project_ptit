package com.smallbizmanager.backend.config;

import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

import lombok.AccessLevel;
import lombok.experimental.FieldDefaults;

// RestClient gọi AI service, tách 3 client vì read timeout khác nhau: chat 65s, upload 60s, còn lại 15s
@Configuration
@FieldDefaults(level = AccessLevel.PRIVATE)
public class AiHttpConfig {

    static final String DEFAULT_BASE_URL = "http://localhost:8000";

    @Value("${ai.base-url:http://localhost:8000}")
    String baseUrl;

    @Value("${ai.http.connect-timeout-ms:5000}")
    long connectTimeoutMs;

    @Value("${ai.http.default-read-timeout-ms:15000}")
    long defaultReadTimeoutMs;

    @Value("${ai.http.chat-read-timeout-ms:65000}")
    long chatReadTimeoutMs;

    @Value("${ai.http.upload-read-timeout-ms:60000}")
    long uploadReadTimeoutMs;

    @Bean
    public AiRestClients aiRestClients() {
        String normalizedBaseUrl = normalizeBaseUrl(baseUrl);
        return new AiRestClients(
                build(normalizedBaseUrl, defaultReadTimeoutMs),
                build(normalizedBaseUrl, chatReadTimeoutMs),
                build(normalizedBaseUrl, uploadReadTimeoutMs),
                normalizedBaseUrl);
    }

    private RestClient build(String targetBaseUrl, long readTimeoutMs) {
        HttpClient httpClient = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1) // kết nối sang AI service mới được
                .connectTimeout(Duration.ofMillis(connectTimeoutMs))
                .build();
        JdkClientHttpRequestFactory requestFactory = new JdkClientHttpRequestFactory(httpClient);
        requestFactory.setReadTimeout(Duration.ofMillis(readTimeoutMs));
        return RestClient.builder()
                .baseUrl(targetBaseUrl)
                .requestFactory(requestFactory)
                .build();
    }

    private String normalizeBaseUrl(String value) {
        String resolved = value == null || value.isBlank() ? DEFAULT_BASE_URL : value.trim();
        return resolved.endsWith("/") ? resolved.substring(0, resolved.length() - 1) : resolved;
    }

    // gom 3 client + base URL vào một bean để inject
    public record AiRestClients(
            RestClient defaultClient,
            RestClient chatClient,
            RestClient uploadClient,
            String baseUrl) {
    }
}

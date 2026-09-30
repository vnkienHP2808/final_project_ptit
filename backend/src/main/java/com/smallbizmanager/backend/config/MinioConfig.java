package com.smallbizmanager.backend.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import io.minio.BucketExistsArgs;
import io.minio.MakeBucketArgs;
import io.minio.MinioClient;
import lombok.AccessLevel;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Configuration
@FieldDefaults(level = AccessLevel.PRIVATE)
@Slf4j
public class MinioConfig {

    @Value("${minio.endpoint}")
    String endpoint;

    @Value("${minio.public-endpoint}") 
    String publicEndpoint; 
    
    @Value("${minio.access-key}")
    String accessKey;

    @Value("${minio.secret-key}") 
    String secretKey;

    @Value("${minio.bucket}")
    String bucket;

    @Bean
    public MinioClient minioClient() {
        return MinioClient.builder()
                .endpoint(endpoint)
                .region("us-east-1")
                .credentials(accessKey, secretKey)
                .build();
    }

    public void ensureBucket(MinioClient client) {
        try {
            boolean exists = client.bucketExists(
                    BucketExistsArgs.builder()
                            .bucket(bucket)
                            .build());
            if (!exists) {
                try {
                    client.makeBucket(MakeBucketArgs.builder()
                            .bucket(bucket)
                            .build());
                } catch (Exception ex) {
                    if (!isAlreadyExists(ex)) {
                        throw ex;
                    }
                }
            }
        } catch (Exception ex) {
            log.warn("Không kiểm tra/tạo được bucket '{}': {}. Upload file sẽ lỗi tới khi MinIO hồi phục.", bucket, ex.getMessage());
        }
    }

    private boolean isAlreadyExists(Exception ex) {
        Throwable cause = ex;
        while (cause != null) {
            String message = String.valueOf(cause.getMessage()).toLowerCase();
            if (message.contains("already exists") || message.contains("bucketalreadyownedbyyou")) {
                return true;
            }
            cause = cause.getCause();
        }
        return false;
    }

    @Bean
    public MinioClient minioPresignClient() {          
        return MinioClient.builder()
                .endpoint(publicEndpoint)    
                .region("us-east-1")        
                .credentials(accessKey, secretKey)
                .build();
    }
}

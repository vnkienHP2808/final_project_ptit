package com.smallbizmanager.backend.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import io.minio.BucketExistsArgs;
import io.minio.MakeBucketArgs;
import io.minio.MinioClient;
import lombok.AccessLevel;
import lombok.experimental.FieldDefaults;

@Configuration
@FieldDefaults(level = AccessLevel.PRIVATE)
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
    public MinioClient minioClient() throws Exception {
        MinioClient client = MinioClient.builder()
                .endpoint(endpoint)
                .region("us-east-1") 
                .credentials(accessKey, secretKey)
                .build();

        boolean exists = client.bucketExists(
                BucketExistsArgs.builder()
                .bucket(bucket)
                .build()
        );
        
        if (!exists) {
            client.makeBucket(MakeBucketArgs.builder()
                                    .bucket(bucket)
                                    .build()
            );
        }
        return client;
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

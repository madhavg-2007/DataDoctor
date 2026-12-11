
package com.datadoctor.dataset;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.*;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.net.URI;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api")
public class DatasetController {

    private final RestTemplate processingRestTemplate;
    private final DatasetRepository repository;
    private final ObjectMapper mapper;
    private final String processingServiceUrl;

    public DatasetController(
            RestTemplate processingRestTemplate,
            DatasetRepository repository,
            ObjectMapper mapper,
            @Value("${processing.service.url}") String processingServiceUrl) {

        this.processingRestTemplate = processingRestTemplate;
        this.repository = repository;
        this.mapper = mapper;
        this.processingServiceUrl = processingServiceUrl;
    }

    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "ok", "service", "java-api");
    }

    @PostMapping(
            value = "/datasets/analyze",
            consumes = MediaType.MULTIPART_FORM_DATA_VALUE
    )
    public Map<String, Object> analyze(
            @RequestPart("file") MultipartFile file) throws IOException {

        if (file == null || file.isEmpty()) {
            throw new IllegalArgumentException(
                    "Please select a non-empty CSV file."
            );
        }

        String filename = file.getOriginalFilename();

        if (filename == null ||
                !filename.toLowerCase().endsWith(".csv")) {
            throw new IllegalArgumentException(
                    "Only CSV files are supported in this starter."
            );
        }

        // Prepare CSV bytes with the original filename.
        ByteArrayResource csvResource =
                new ByteArrayResource(file.getBytes()) {
                    @Override
                    public String getFilename() {
                        return filename;
                    }
                };

        // Create the multipart file part.
        HttpHeaders fileHeaders = new HttpHeaders();
        fileHeaders.setContentType(MediaType.parseMediaType("text/csv"));
        fileHeaders.setContentDisposition(
                ContentDisposition.formData()
                        .name("file")
                        .filename(filename)
                        .build()
        );

        HttpEntity<ByteArrayResource> filePart =
                new HttpEntity<>(csvResource, fileHeaders);

        MultiValueMap<String, Object> multipartBody =
                new LinkedMultiValueMap<>();
        multipartBody.add("file", filePart);

        // Send multipart request to Python.
        HttpHeaders requestHeaders = new HttpHeaders();
        requestHeaders.setContentType(MediaType.MULTIPART_FORM_DATA);

        HttpEntity<MultiValueMap<String, Object>> requestEntity =
                new HttpEntity<>(multipartBody, requestHeaders);

        String baseUrl = processingServiceUrl.replaceAll("/+$", "");
        URI pythonEndpoint = URI.create(
                baseUrl + "/internal/analyze"
        );

        Map response = processingRestTemplate.postForObject(
                pythonEndpoint,
                requestEntity,
                Map.class
        );

        if (response == null ||
                !(response.get("profile") instanceof Map profile)) {
            throw new IllegalStateException(
                    "Processing service returned an unexpected response."
            );
        }

        Number rows = (Number) profile.getOrDefault("row_count", 0);
        Number cols = (Number) profile.getOrDefault("column_count", 0);
        Number score = (Number) profile.getOrDefault("quality_score", 0);

        // Save analysis metadata and profile in MySQL.
        Dataset saved = repository.save(
                new Dataset(
                        filename,
                        rows.intValue(),
                        cols.intValue(),
                        score.doubleValue(),
                        mapper.writeValueAsString(profile)
                )
        );

        return Map.of(
                "datasetId", saved.getId(),
                "filename", saved.getOriginalFilename(),
                "profile", profile,
                "createdAt", saved.getCreatedAt()
        );
    }

    @GetMapping("/datasets")
    public List<Dataset> listDatasets() {
        return repository.findAll().stream()
                .sorted((a, b) ->
                        b.getCreatedAt().compareTo(a.getCreatedAt()))
                .toList();
    }
}

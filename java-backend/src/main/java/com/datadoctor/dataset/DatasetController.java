
package com.datadoctor.dataset;

import com.datadoctor.user.User;
import com.datadoctor.user.UserRepository;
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
import java.security.Principal;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api")
public class DatasetController {

    private final RestTemplate processingRestTemplate;
    private final DatasetRepository repository;
    private final UserRepository users;
    private final ObjectMapper mapper;
    private final DatasetStorageService storageService;
    private final String processingServiceUrl;

    public DatasetController(
            RestTemplate processingRestTemplate,
            DatasetRepository repository,
            UserRepository users,
            ObjectMapper mapper,
            DatasetStorageService storageService,
            @Value("${processing.service.url}") String processingServiceUrl) {

        this.processingRestTemplate = processingRestTemplate;
        this.repository = repository;
        this.users = users;
        this.mapper = mapper;
        this.storageService = storageService;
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
            @RequestPart("file") MultipartFile file,
            Principal principal) throws IOException {

        if (file == null || file.isEmpty()) {
            throw new IllegalArgumentException(
                "Please select a non-empty CSV file."
            );
        }

        if (principal == null) {
            throw new IllegalStateException(
                "Authentication is required."
            );
        }

        String filename = file.getOriginalFilename();

        if (filename == null ||
                !filename.toLowerCase().endsWith(".csv")) {
            throw new IllegalArgumentException(
                "Only CSV files are supported."
            );
        }

        User owner = users.findByEmail(principal.getName())
                .orElseThrow(() ->
                    new IllegalStateException(
                        "Authenticated account was not found."
                    )
                );

        byte[] fileBytes = file.getBytes();

        ByteArrayResource resource = new ByteArrayResource(fileBytes) {
            @Override
            public String getFilename() {
                return "upload.csv";
            }
        };

        HttpHeaders partHeaders = new HttpHeaders();
        partHeaders.setContentType(MediaType.parseMediaType("text/csv"));
        partHeaders.setContentDisposition(
            ContentDisposition.formData()
                .name("file")
                .filename("upload.csv")
                .build()
        );

        MultiValueMap<String, Object> body =
                new LinkedMultiValueMap<>();

        body.add("file", new HttpEntity<>(resource, partHeaders));

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.MULTIPART_FORM_DATA);

        String base = processingServiceUrl.replaceAll("/+$", "");

        Map response = processingRestTemplate.postForObject(
            URI.create(base + "/internal/analyze"),
            new HttpEntity<>(body, headers),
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

        // Preserve the original file only after successful analysis.
        String storagePath = storageService.storeOriginal(fileBytes);

        Dataset saved;

        try {
            Dataset dataset = new Dataset(
                filename,
                rows.intValue(),
                cols.intValue(),
                score.doubleValue(),
                mapper.writeValueAsString(profile),
                owner
            );

            dataset.setOriginalStoragePath(storagePath);
            saved = repository.save(dataset);

        } catch (RuntimeException | IOException exception) {

            try {
                storageService.deleteOriginal(storagePath);
            } catch (IOException cleanupException) {
                exception.addSuppressed(cleanupException);
            }

            throw exception;
        }

        return Map.of(
            "datasetId", saved.getId(),
            "filename", saved.getOriginalFilename(),
            "profile", profile,
            "createdAt", saved.getCreatedAt()
        );
    }

    @GetMapping("/datasets")
    public List<Map<String, Object>> listDatasets(
            Principal principal) {

        if (principal == null) {
            throw new IllegalStateException(
                "Authentication is required."
            );
        }

        return repository
            .findAllByOwner_EmailOrderByCreatedAtDesc(
                principal.getName()
            )
            .stream()
            .map(item -> Map.<String, Object>of(
                "id", item.getId(),
                "originalFilename", item.getOriginalFilename(),
                "rowCount", item.getRowCount(),
                "columnCount", item.getColumnCount(),
                "qualityScore", item.getQualityScore(),
                "createdAt", item.getCreatedAt()
            ))
            .toList();
    }
}

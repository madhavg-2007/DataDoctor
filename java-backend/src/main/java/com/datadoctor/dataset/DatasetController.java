
package com.datadoctor.dataset;

import com.datadoctor.user.User;
import com.datadoctor.user.UserRepository;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.*;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.net.URI;
import java.security.Principal;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api")
public class DatasetController {

    private final RestTemplate processingRestTemplate;
    private final DatasetRepository repository;
    private final DatasetExportRepository exportRepository;
    private final UserRepository users;
    private final ObjectMapper mapper;
    private final DatasetStorageService storageService;
    private final String processingServiceUrl;

    public DatasetController(
            RestTemplate processingRestTemplate,
            DatasetRepository repository,
            DatasetExportRepository exportRepository,
            UserRepository users,
            ObjectMapper mapper,
            DatasetStorageService storageService,
            @Value("${processing.service.url}") String processingServiceUrl) {

        this.processingRestTemplate = processingRestTemplate;
        this.repository = repository;
        this.exportRepository = exportRepository;
        this.users = users;
        this.mapper = mapper;
        this.storageService = storageService;
        this.processingServiceUrl = processingServiceUrl;
    }

    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "ok", "service", "java-api");
    }

    @PostMapping(value = "/datasets/analyze", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public Map<String, Object> analyze(
            @RequestPart("file") MultipartFile file,
            Principal principal) throws IOException {

        requirePrincipal(principal);

        if (file == null || file.isEmpty()) {
            throw new IllegalArgumentException(
                    "Please select a non-empty CSV or XLSX file."
            );
        }

        String filename = safeFilename(file.getOriginalFilename());
        String extension = extension(filename);

        if (!extension.equals("csv") && !extension.equals("xlsx")) {
            throw new IllegalArgumentException(
                    "Only CSV and XLSX files are supported."
            );
        }

        User owner = users.findByEmail(principal.getName())
                .orElseThrow(() -> new IllegalStateException(
                        "Authenticated account was not found."
                ));

        byte[] fileBytes = file.getBytes();

        Map response = postMultipart(
                "/internal/analyze",
                fileBytes,
                filename,
                null,
                null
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

        String storagePath = storageService.storeOriginal(
                fileBytes,
                extension
        );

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

    @PostMapping(
            value = "/datasets/{id}/preview",
            consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public Map preview(
            @PathVariable Long id,
            @RequestBody Map<String, Object> options,
            Principal principal) throws IOException {

        Dataset dataset = ownedDataset(id, principal);

        byte[] original = readOriginalOrNotFound(dataset);

        return postMultipart(
                "/internal/preview",
                original,
                dataset.getOriginalFilename(),
                options,
                null
        );
    }

    public record AiQuestionRequest(
            @NotBlank(message = "Question is required.")
            @Size(max = 500, message = "Question must be 500 characters or fewer.")
            String question) {}

    // Generates AI-assisted quality insights and cleaning recommendations for an owned dataset.
    @PostMapping("/datasets/{id}/ai/recommendations")
    public Map<String, Object> aiRecommendations(
            @PathVariable Long id,
            Principal principal) throws IOException {

        Dataset dataset = ownedDataset(id, principal);
        byte[] original = readOriginalOrNotFound(dataset);

        try {
            ResponseEntity<Map> response = processingRestTemplate.postForEntity(
                    processingUri("/internal/ai/analyze"),
                    multipartWithFields(original, dataset.getOriginalFilename(), Map.of()),
                    Map.class
            );
            @SuppressWarnings("unchecked")
            Map<String, Object> body = response.getBody();
            if (body != null) {
                return body;
            }
        } catch (HttpStatusCodeException exception) {
            if (exception.getStatusCode().is4xxClientError()) {
                throw new ResponseStatusException(
                        HttpStatus.BAD_REQUEST,
                        "The processing service could not analyze the dataset for AI recommendations."
                );
            }
        } catch (RestClientException ignored) {
            // Fall through to graceful AI unavailable payload.
        }

        return aiUnavailableResponse(
                "AI assistant is currently unreachable. Deterministic profiling and manual cleaning remain available.",
                false
        );
    }

    // Answers a natural-language question about an owned dataset's quality.
    @PostMapping(
            value = "/datasets/{id}/ai/ask",
            consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public Map<String, Object> aiAsk(
            @PathVariable Long id,
            @Valid @RequestBody AiQuestionRequest request,
            Principal principal) throws IOException {

        Dataset dataset = ownedDataset(id, principal);
        byte[] original = readOriginalOrNotFound(dataset);

        try {
            ResponseEntity<Map> response = processingRestTemplate.postForEntity(
                    processingUri("/internal/ai/ask"),
                    multipartWithFields(
                            original,
                            dataset.getOriginalFilename(),
                            Map.of("question", request.question().trim())
                    ),
                    Map.class
            );
            @SuppressWarnings("unchecked")
            Map<String, Object> body = response.getBody();
            if (body != null) {
                return body;
            }
        } catch (HttpStatusCodeException exception) {
            if (exception.getStatusCode().is4xxClientError()) {
                throw new ResponseStatusException(
                        HttpStatus.BAD_REQUEST,
                        "The processing service could not process the question."
                );
            }
        } catch (RestClientException ignored) {
            // Fall through to graceful AI unavailable payload.
        }

        return aiUnavailableResponse(
                "AI Q&A is currently unreachable. Deterministic profiling and manual cleaning remain available.",
                true
        );
    }

    @PostMapping(
            value = "/datasets/{id}/export",
            consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<byte[]> export(
            @PathVariable Long id,
            @RequestBody Map<String, Object> request,
            Principal principal) throws IOException {

        Dataset dataset = ownedDataset(id, principal);

        Object rawOptions = request.getOrDefault("options", Map.of());

        if (!(rawOptions instanceof Map<?, ?> options)) {
            throw new IllegalArgumentException(
                    "Cleaning options must be an object."
            );
        }

        String format = String.valueOf(
                request.getOrDefault("format", "csv")
        ).toLowerCase();

        if (!format.equals("csv") && !format.equals("xlsx")) {
            throw new IllegalArgumentException(
                    "Export format must be csv or xlsx."
            );
        }

        String optionsJson = mapper.writeValueAsString(options);

        byte[] original = readOriginalOrNotFound(dataset);

        ResponseEntity<byte[]> processed = postMultipartBytes(
                "/internal/export",
                original,
                dataset.getOriginalFilename(),
                options,
                format
        );

        if (!processed.getStatusCode().is2xxSuccessful()
                || processed.getBody() == null
                || processed.getBody().length == 0) {

            throw new IllegalStateException(
                    "Processing service could not create the cleaned file."
            );
        }

        byte[] exportBytes = processed.getBody();

        String stem = dataset.getOriginalFilename()
                .replaceFirst("(?i)\\.(csv|xlsx)$", "")
                .replaceAll("[^A-Za-z0-9._-]", "_");

        String suffix = format.equals("xlsx") ? ".xlsx" : ".csv";

        String downloadFilename = stem + "-cleaned" + suffix;

        String storagePath = storageService.storeExport(
                exportBytes,
                format
        );

        try {
            DatasetExport exportRecord = new DatasetExport(
                    dataset,
                    format.toUpperCase(),
                    downloadFilename,
                    storagePath,
                    (long) exportBytes.length,
                    optionsJson
            );

            exportRepository.save(exportRecord);

        } catch (RuntimeException exception) {

            try {
                storageService.deleteExport(storagePath);
            } catch (IOException cleanupException) {
                exception.addSuppressed(cleanupException);
            }

            throw exception;
        }

        return exportResponse(exportBytes, downloadFilename, format);
    }

    // Returns all exports belonging to a dataset owned by the current user.
    @GetMapping("/datasets/{id}/exports")
    public List<Map<String, Object>> exportHistory(
            @PathVariable Long id,
            Principal principal) {

        ownedDataset(id, principal);

        return exportRepository
                .findAllByDataset_IdAndDataset_Owner_EmailOrderByCreatedAtDesc(
                        id,
                        principal.getName()
                )
                .stream()
                .map(this::exportHistoryItem)
                .toList();
    }

    // Downloads a previously saved export after verifying its owner.
    @GetMapping("/exports/{exportId}/download")
    public ResponseEntity<byte[]> downloadExport(
            @PathVariable Long exportId,
            Principal principal) throws IOException {

        requirePrincipal(principal);

        DatasetExport exportRecord = exportRepository
                .findByIdAndDataset_Owner_Email(
                        exportId,
                        principal.getName()
                )
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Export not found."
                ));

        byte[] fileBytes;

        try {
            fileBytes = storageService.readExport(
                    exportRecord.getStoragePath()
            );
        } catch (SecurityException exception) {
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND,
                    "Export file is unavailable."
            );
        }

        String format = exportRecord.getFormat().toLowerCase();

        if (!format.equals("csv") && !format.equals("xlsx")) {
            throw new ResponseStatusException(
                    HttpStatus.INTERNAL_SERVER_ERROR,
                    "Stored export format is invalid."
            );
        }

        return exportResponse(
                fileBytes,
                exportRecord.getFilename(),
                format
        );
    }

    @GetMapping("/datasets")
    public List<Map<String, Object>> listDatasets(Principal principal) {

        requirePrincipal(principal);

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

    private Map<String, Object> exportHistoryItem(
            DatasetExport exportRecord) {

        Map<String, Object> item = new LinkedHashMap<>();

        item.put("id", exportRecord.getId());
        item.put("datasetId", exportRecord.getDataset().getId());
        item.put("format", exportRecord.getFormat());
        item.put("filename", exportRecord.getFilename());
        item.put("fileSizeBytes", exportRecord.getFileSizeBytes());
        item.put("createdAt", exportRecord.getCreatedAt());

        try {
            Object options = mapper.readValue(
                    exportRecord.getCleaningOptionsJson(),
                    new TypeReference<Object>() {}
            );

            item.put("cleaningOptions", options);

        } catch (IOException exception) {
            item.put("cleaningOptions", null);
        }

        item.put(
                "downloadUrl",
                "/api/exports/" + exportRecord.getId() + "/download"
        );

        return item;
    }

    private ResponseEntity<byte[]> exportResponse(
            byte[] bytes,
            String filename,
            String format) {

        HttpHeaders headers = new HttpHeaders();

        headers.setContentType(
                format.equals("xlsx")
                        ? MediaType.parseMediaType(
                                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        )
                        : new MediaType(
                                "text",
                                "csv",
                                java.nio.charset.StandardCharsets.UTF_8
                        )
        );

        headers.setContentDisposition(
                ContentDisposition.attachment()
                        .filename(filename)
                        .build()
        );

        headers.setContentLength(bytes.length);

        return new ResponseEntity<>(
                bytes,
                headers,
                HttpStatus.OK
        );
    }

    private Dataset ownedDataset(Long id, Principal principal) {

        requirePrincipal(principal);

        return repository.findByIdAndOwner_Email(
                id,
                principal.getName()
        ).orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND,
                "Dataset not found."
        ));
    }

    private void requirePrincipal(Principal principal) {

        if (principal == null) {
            throw new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED,
                    "Authentication is required."
            );
        }
    }

    private String safeFilename(String filename) {

        if (filename == null || filename.isBlank()) {
            throw new IllegalArgumentException("Filename is required.");
        }

        return filename.replace('\\', '/')
                .substring(
                        filename.replace('\\', '/').lastIndexOf('/') + 1
                );
    }

    private String extension(String filename) {

        int dot = filename.lastIndexOf('.');

        return dot < 0
                ? ""
                : filename.substring(dot + 1).toLowerCase();
    }

    private Map postMultipart(
            String path,
            byte[] bytes,
            String filename,
            Map<String, Object> options,
            String format) {

        try {
            ResponseEntity<Map> response =
                    processingRestTemplate.postForEntity(
                            processingUri(path),
                            multipart(bytes, filename, options, format),
                            Map.class
                    );

            return response.getBody();

        } catch (HttpStatusCodeException exception) {

            HttpStatus status = exception.getStatusCode()
                    .is4xxClientError()
                    ? HttpStatus.BAD_REQUEST
                    : HttpStatus.BAD_GATEWAY;

            throw new ResponseStatusException(
                    status,
                    "The processing service could not complete the request."
            );
        }
    }

    private ResponseEntity<byte[]> postMultipartBytes(
            String path,
            byte[] bytes,
            String filename,
            Map<?, ?> options,
            String format) {

        try {
            @SuppressWarnings("unchecked")
            Map<String, Object> typedOptions =
                    (Map<String, Object>) options;

            return processingRestTemplate.postForEntity(
                    processingUri(path),
                    multipart(bytes, filename, typedOptions, format),
                    byte[].class
            );

        } catch (HttpStatusCodeException exception) {

            HttpStatus status = exception.getStatusCode()
                    .is4xxClientError()
                    ? HttpStatus.BAD_REQUEST
                    : HttpStatus.BAD_GATEWAY;

            throw new ResponseStatusException(
                    status,
                    "The processing service could not create the cleaned file."
            );
        }
    }

    private URI processingUri(String path) {

        return URI.create(
                processingServiceUrl.replaceAll("/+$", "") + path
        );
    }

    private byte[] readOriginalOrNotFound(Dataset dataset) throws IOException {
        try {
            return storageService.readOriginal(dataset.getOriginalStoragePath());
        } catch (SecurityException exception) {
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND,
                    "Original dataset file is unavailable."
            );
        }
    }

    private Map<String, Object> aiUnavailableResponse(String message, boolean isQuestion) {
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("available", false);
        payload.put("provider", "gemini");
        payload.put("status", "unavailable");
        payload.put("message", message);
        if (isQuestion) {
            payload.put("answer", null);
            payload.put("referenced_columns", List.of());
            payload.put("suggested_followups", List.of());
        } else {
            payload.put("summary", null);
            payload.put("column_insights", List.of());
            payload.put("anomalies", List.of());
            payload.put("recommendations", List.of());
        }
        return payload;
    }

    private HttpEntity<MultiValueMap<String, Object>> multipartWithFields(
            byte[] bytes,
            String filename,
            Map<String, String> fields) {

        ByteArrayResource resource = new ByteArrayResource(bytes) {
            @Override
            public String getFilename() {
                return filename;
            }
        };

        HttpHeaders partHeaders = new HttpHeaders();
        partHeaders.setContentType(
                filename.toLowerCase().endsWith(".xlsx")
                        ? MediaType.parseMediaType(
                                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        )
                        : MediaType.parseMediaType("text/csv")
        );
        partHeaders.setContentDisposition(
                ContentDisposition.formData()
                        .name("file")
                        .filename(filename)
                        .build()
        );

        MultiValueMap<String, Object> body = new LinkedMultiValueMap<>();
        body.add("file", new HttpEntity<>(resource, partHeaders));
        fields.forEach(body::add);

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.MULTIPART_FORM_DATA);

        return new HttpEntity<>(body, headers);
    }

    private HttpEntity<MultiValueMap<String, Object>> multipart(
            byte[] bytes,
            String filename,
            Map<String, Object> options,
            String format) {

        Map<String, String> fields = new LinkedHashMap<>();
        if (options != null) {
            fields.put("options", toJson(options));
        }
        if (format != null) {
            fields.put("output_format", format);
        }
        return multipartWithFields(bytes, filename, fields);
    }

    private String toJson(Map<String, Object> value) {

        try {
            return mapper.writeValueAsString(value);
        } catch (IOException exception) {
            throw new IllegalArgumentException(
                    "Invalid cleaning options.",
                    exception
            );
        }
    }
}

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
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api")
public class DatasetController {
    private final RestTemplate processingRestTemplate;
    private final DatasetRepository repository;
    private final UserRepository users;
    private final ObjectMapper mapper;
    private final String processingServiceUrl;

    public DatasetController(RestTemplate processingRestTemplate, DatasetRepository repository,
            UserRepository users, ObjectMapper mapper,
            @Value("${processing.service.url}") String processingServiceUrl) {
        this.processingRestTemplate = processingRestTemplate;
        this.repository = repository;
        this.users = users;
        this.mapper = mapper;
        this.processingServiceUrl = processingServiceUrl;
    }

    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "ok", "service", "java-api");
    }

    @PostMapping(value = "/datasets/analyze", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public Map<String, Object> analyze(@RequestPart("file") MultipartFile file,
                                       java.security.Principal principal) throws IOException {
        if (file == null || file.isEmpty())
            throw new IllegalArgumentException("Please select a non-empty CSV file.");
        String filename = file.getOriginalFilename();
        if (filename == null || !filename.toLowerCase().endsWith(".csv"))
            throw new IllegalArgumentException("Only CSV files are supported.");

        User owner = users.findByEmail(principal.getName())
                .orElseThrow(() -> new IllegalStateException("Authenticated user was not found."));
        ByteArrayResource resource = new ByteArrayResource(file.getBytes()) {
            @Override public String getFilename() { return filename; }
        };
        HttpHeaders partHeaders = new HttpHeaders();
        partHeaders.setContentType(MediaType.parseMediaType("text/csv"));
        partHeaders.setContentDisposition(ContentDisposition.formData().name("file").filename(filename).build());
        MultiValueMap<String, Object> body = new LinkedMultiValueMap<>();
        body.add("file", new HttpEntity<>(resource, partHeaders));
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.MULTIPART_FORM_DATA);
        String base = processingServiceUrl.replaceAll("/+$", "");
        Map response = processingRestTemplate.postForObject(
                URI.create(base + "/internal/analyze"),
                new HttpEntity<>(body, headers), Map.class);
        if (response == null || !(response.get("profile") instanceof Map profile))
            throw new IllegalStateException("Processing service returned an unexpected response.");

        Number rows = (Number) profile.getOrDefault("row_count", 0);
        Number cols = (Number) profile.getOrDefault("column_count", 0);
        Number score = (Number) profile.getOrDefault("quality_score", 0);
        Dataset saved = repository.save(new Dataset(filename, rows.intValue(), cols.intValue(),
                score.doubleValue(), mapper.writeValueAsString(profile), owner));
        return Map.of("datasetId", saved.getId(), "filename", saved.getOriginalFilename(),
                "profile", profile, "createdAt", saved.getCreatedAt());
    }

    @GetMapping("/datasets")
    public List<Dataset> listDatasets(java.security.Principal principal) {
        return repository.findAllByOwner_EmailOrderByCreatedAtDesc(principal.getName());
    }
}

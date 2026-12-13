package com.datadoctor.dataset;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestTemplate;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

import static org.hamcrest.Matchers.hasSize;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class DatasetAiControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private RestTemplate processingRestTemplate;

    @Autowired
    private ObjectMapper mapper;

    private MockRestServiceServer mockServer;

    @BeforeEach
    void setUp() {
        mockServer = MockRestServiceServer.bindTo(processingRestTemplate).build();
    }

    private String registerAndGetToken(String name) throws Exception {
        String email = name + "-" + UUID.randomUUID() + "@example.com";
        String body = mapper.writeValueAsString(java.util.Map.of(
                "name", name,
                "email", email,
                "password", "SecurePass123!"
        ));
        MvcResult result = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isCreated())
                .andReturn();
        JsonNode json = mapper.readTree(result.getResponse().getContentAsString());
        return json.get("token").asText();
    }

    private long uploadDataset(String token) throws Exception {
        mockServer.expect(requestTo("http://localhost:8001/internal/analyze"))
                .andExpect(method(HttpMethod.POST))
                .andRespond(withSuccess(
                        "{\"filename\":\"sample.csv\",\"profile\":{\"row_count\":3,\"column_count\":2,\"quality_score\":85.0}}",
                        MediaType.APPLICATION_JSON
                ));

        MockMultipartFile file = new MockMultipartFile(
                "file",
                "sample.csv",
                "text/csv",
                "name,age\nAda,25\nBob,\n".getBytes(StandardCharsets.UTF_8)
        );

        MvcResult result = mockMvc.perform(multipart("/api/datasets/analyze")
                        .file(file)
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andReturn();

        mockServer.verify();
        mockServer.reset();

        JsonNode json = mapper.readTree(result.getResponse().getContentAsString());
        return json.get("datasetId").asLong();
    }

    @Test
    void shouldRequireAuthForAiEndpoints() throws Exception {
        mockMvc.perform(post("/api/datasets/1/ai/recommendations"))
                .andExpect(status().isUnauthorized());

        mockMvc.perform(post("/api/datasets/1/ai/ask")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"Any issues?\"}"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void shouldReturnAiRecommendationsForOwnerAndBlockOtherUsers() throws Exception {
        String ownerToken = registerAndGetToken("owner");
        String otherToken = registerAndGetToken("other");
        long datasetId = uploadDataset(ownerToken);

        String aiResponse = """
                {
                  "filename": "sample.csv",
                  "available": true,
                  "provider": "gemini",
                  "model": "gemini-3.5-flash-lite",
                  "status": "ok",
                  "summary": "Age has 1 missing value.",
                  "column_insights": [],
                  "anomalies": [],
                  "recommendations": [
                    {
                      "id": "rec-1",
                      "title": "Fill missing age",
                      "category": "missing_values",
                      "action_type": "fill_missing",
                      "applicable": true,
                      "proposed_operation": {
                        "action_type": "fill_missing",
                        "missing_strategy": "median",
                        "columns": ["age"]
                      },
                      "reason": "Median avoids skew.",
                      "impact": "Fills 1 cell.",
                      "confidence": "high"
                    }
                  ]
                }
                """;

        mockServer.expect(requestTo("http://localhost:8001/internal/ai/analyze"))
                .andExpect(method(HttpMethod.POST))
                .andRespond(withSuccess(aiResponse, MediaType.APPLICATION_JSON));

        mockMvc.perform(post("/api/datasets/" + datasetId + "/ai/recommendations")
                        .header("Authorization", "Bearer " + ownerToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.available").value(true))
                .andExpect(jsonPath("$.recommendations", hasSize(1)))
                .andExpect(jsonPath("$.recommendations[0].id").value("rec-1"));

        mockServer.verify();
        mockServer.reset();

        // Cross-user access must be denied with 404
        mockMvc.perform(post("/api/datasets/" + datasetId + "/ai/recommendations")
                        .header("Authorization", "Bearer " + otherToken))
                .andExpect(status().isNotFound());

        mockMvc.perform(post("/api/datasets/" + datasetId + "/ai/ask")
                        .header("Authorization", "Bearer " + otherToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"Any issues?\"}"))
                .andExpect(status().isNotFound());
    }

    @Test
    void shouldHandleUnavailableAiProcessingServiceGracefully() throws Exception {
        String ownerToken = registerAndGetToken("graceful");
        long datasetId = uploadDataset(ownerToken);

        mockServer.expect(requestTo("http://localhost:8001/internal/ai/analyze"))
                .andExpect(method(HttpMethod.POST))
                .andRespond(request -> {
                    throw new ResourceAccessException("Connection refused");
                });

        mockMvc.perform(post("/api/datasets/" + datasetId + "/ai/recommendations")
                        .header("Authorization", "Bearer " + ownerToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.available").value(false))
                .andExpect(jsonPath("$.status").value("unavailable"))
                .andExpect(jsonPath("$.recommendations", hasSize(0)));

        mockServer.verify();
    }

    @Test
    void shouldValidateAndForwardNaturalLanguageQuestion() throws Exception {
        String ownerToken = registerAndGetToken("asker");
        long datasetId = uploadDataset(ownerToken);

        mockMvc.perform(post("/api/datasets/" + datasetId + "/ai/ask")
                        .header("Authorization", "Bearer " + ownerToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"   \"}"))
                .andExpect(status().isBadRequest());

        mockServer.expect(requestTo("http://localhost:8001/internal/ai/ask"))
                .andExpect(method(HttpMethod.POST))
                .andRespond(withSuccess(
                        "{\"available\":true,\"provider\":\"gemini\",\"status\":\"ok\",\"answer\":\"Age has 1 missing value.\",\"referenced_columns\":[\"age\"],\"suggested_followups\":[]}",
                        MediaType.APPLICATION_JSON
                ));

        mockMvc.perform(post("/api/datasets/" + datasetId + "/ai/ask")
                        .header("Authorization", "Bearer " + ownerToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"Where are missing values?\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.available").value(true))
                .andExpect(jsonPath("$.answer").value("Age has 1 missing value."))
                .andExpect(jsonPath("$.referenced_columns[0]").value("age"));

        mockServer.verify();
    }

    @Test
    void shouldForwardApprovedActionsOnPreviewAndExport() throws Exception {
        String ownerToken = registerAndGetToken("exporter");
        long datasetId = uploadDataset(ownerToken);

        mockServer.expect(requestTo("http://localhost:8001/internal/preview"))
                .andExpect(method(HttpMethod.POST))
                .andRespond(withSuccess(
                        "{\"filename\":\"sample.csv\",\"summary\":{\"original_row_count\":2,\"preview_row_count\":2,\"changes\":{\"duplicates_removed\":0,\"missing_values_filled\":1}},\"preview_columns\":[\"name\",\"age\"],\"preview_data\":[],\"preview_truncated\":false}",
                        MediaType.APPLICATION_JSON
                ));

        String previewOptions = """
                {
                  "remove_duplicates": false,
                  "missing_strategy": "none",
                  "column_actions": [
                    {
                      "action_type": "fill_missing",
                      "missing_strategy": "median",
                      "columns": ["age"]
                    }
                  ]
                }
                """;

        mockMvc.perform(post("/api/datasets/" + datasetId + "/preview")
                        .header("Authorization", "Bearer " + ownerToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(previewOptions))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.summary.changes.missing_values_filled").value(1));

        mockServer.verify();
        mockServer.reset();

        mockServer.expect(requestTo("http://localhost:8001/internal/export"))
                .andExpect(method(HttpMethod.POST))
                .andRespond(withStatus(HttpStatus.OK)
                        .contentType(MediaType.TEXT_PLAIN)
                        .body("name,age\nAda,25\nBob,25\n"));

        mockMvc.perform(post("/api/datasets/" + datasetId + "/export")
                        .header("Authorization", "Bearer " + ownerToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"format\":\"csv\",\"options\":" + previewOptions + "}"))
                .andExpect(status().isOk());

        mockServer.verify();
    }
}

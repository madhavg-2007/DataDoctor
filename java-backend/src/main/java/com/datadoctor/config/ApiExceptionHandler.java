
package com.datadoctor.config;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

@RestControllerAdvice
public class ApiExceptionHandler {

    private static final Logger logger =
            LoggerFactory.getLogger(ApiExceptionHandler.class);

    @ExceptionHandler(IllegalArgumentException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Map<String, String> badRequest(IllegalArgumentException ex) {

        logger.warn("Bad request: {}", ex.getMessage());

        return Map.of("error", ex.getMessage());
    }

    @ExceptionHandler(Exception.class)
    @ResponseStatus(HttpStatus.INTERNAL_SERVER_ERROR)
    public Map<String, String> serverError(Exception ex) {

        logger.error("Request failed with exception:", ex);

        return Map.of(
                "error",
                "Request failed. Check Java backend terminal logs.",
                "details",
                ex.getMessage() == null
                        ? "No additional details available."
                        : ex.getMessage()
        );
    }
}

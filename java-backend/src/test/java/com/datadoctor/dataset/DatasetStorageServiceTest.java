
package com.datadoctor.dataset;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

class DatasetStorageServiceTest {

    @TempDir
    Path tempDir;

    private DatasetStorageService storageService;

    @BeforeEach
    void setUp() {
        storageService = new DatasetStorageService(tempDir.toString());
    }

    @Test
    void shouldStoreAndReadOriginalCsv() throws IOException {
        byte[] content = "name,age\nA,20".getBytes();

        String path = storageService.storeOriginal(content, "csv");

        assertTrue(path.startsWith("originals/"));
        assertTrue(path.endsWith(".csv"));
        assertArrayEquals(content, storageService.readOriginal(path));
    }

    @Test
    void shouldStoreAndReadOriginalXlsx() throws IOException {
        byte[] content = {1, 2, 3, 4};

        String path = storageService.storeOriginal(content, "xlsx");

        assertTrue(path.endsWith(".xlsx"));
        assertArrayEquals(content, storageService.readOriginal(path));
    }

    @Test
    void shouldStoreAndReadExport() throws IOException {
        byte[] content = {10, 20, 30};

        String path = storageService.storeExport(content, "csv");

        assertTrue(path.startsWith("cleaned/"));
        assertArrayEquals(content, storageService.readExport(path));
    }

    @Test
    void shouldRejectEmptyOriginalFile() {
        assertThrows(
                IllegalArgumentException.class,
                () -> storageService.storeOriginal(new byte[0])
        );
    }

    @Test
    void shouldRejectEmptyExport() {
        assertThrows(
                IllegalArgumentException.class,
                () -> storageService.storeExport(new byte[0], "csv")
        );
    }

    @Test
    void shouldRejectUnsupportedExtension() {
        assertThrows(
                IllegalArgumentException.class,
                () -> storageService.storeOriginal(new byte[]{1}, "txt")
        );
    }

    @Test
    void shouldRejectOriginalPathTraversal() {
        assertThrows(
                SecurityException.class,
                () -> storageService.readOriginal("cleaned/file.csv")
        );
    }

    @Test
    void shouldRejectExportPathTraversal() {
        assertThrows(
                SecurityException.class,
                () -> storageService.readExport("originals/file.csv")
        );
    }

    @Test
    void shouldDeleteOriginalFile() throws IOException {
        String path = storageService.storeOriginal(
                new byte[]{1, 2, 3}, "csv"
        );

        storageService.deleteOriginal(path);

        assertFalse(Files.exists(tempDir.resolve(path)));
    }

    @Test
    void shouldDeleteExportFile() throws IOException {
        String path = storageService.storeExport(
                new byte[]{1, 2, 3}, "csv"
        );

        storageService.deleteExport(path);

        assertFalse(Files.exists(tempDir.resolve(path)));
    }
}

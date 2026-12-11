package org.foodbridge.desktop;
import java.net.URI;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BackendOriginTest {
    @Test void allowsLoopbackAndTls() {
        assertEquals("http://127.0.0.1:8000",BackendOrigin.parse("http://127.0.0.1:8000/").toString());
        assertEquals("https://example.org",BackendOrigin.parse("https://example.org").toString());
        assertThrows(IllegalArgumentException.class,()->BackendOrigin.parse("http://example.org"));
    }

    @Test void matchesSchemeHostAndPort() {
        URI base=BackendOrigin.parse("https://example.org");
        assertTrue(BackendOrigin.contains(base,URI.create("https://example.org:443/api/v1/health")));
        assertFalse(BackendOrigin.contains(base,URI.create("https://example.org:8000")));
        assertFalse(BackendOrigin.contains(base,URI.create("https://other.example.org")));
    }
}

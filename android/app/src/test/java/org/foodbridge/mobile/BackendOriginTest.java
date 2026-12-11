package org.foodbridge.mobile;

import java.net.URI;
import org.junit.Test;
import static org.junit.Assert.*;

public class BackendOriginTest {
    @Test public void debugAllowsPrivateAddressesOnly() {
        assertEquals("http://10.0.2.2:8000",BackendOrigin.parse("http://10.0.2.2:8000/",true).toString());
        assertThrows(IllegalArgumentException.class,()->BackendOrigin.parse("http://example.com",true));
    }
    @Test public void checksCompleteOrigin() {
        URI backend = BackendOrigin.parse("https://example.org",false);
        assertTrue(BackendOrigin.contains(backend,URI.create("https://example.org:443/api/v1/health")));
        assertFalse(BackendOrigin.contains(backend,URI.create("https://example.org:444/api/v1/health")));
        assertThrows(IllegalArgumentException.class,()->BackendOrigin.parse("http://192.168.1.2:8000",false));
    }
}

package org.foodbridge.desktop;

import java.net.URI;
import java.util.Locale;

final class BackendOrigin {
    private BackendOrigin() {}

    static URI parse(String value) {
        URI origin = URI.create(value.trim());
        String host = origin.getHost();
        if (host == null || origin.getUserInfo() != null || origin.getQuery() != null || origin.getFragment() != null
                || (!origin.getPath().isEmpty() && !origin.getPath().equals("/")) || origin.getPort() > 65535) {
            throw new IllegalArgumentException("Enter the backend origin without a page path.");
        }
        String scheme = origin.getScheme().toLowerCase(Locale.ROOT);
        if (!scheme.equals("https") && !(scheme.equals("http") && privateAddress(host))) {
            throw new IllegalArgumentException("Use HTTPS or a local development address.");
        }
        return URI.create(scheme + "://" + origin.getRawAuthority().toLowerCase(Locale.ROOT));
    }

    static boolean contains(URI origin, URI other) {
        return other.getHost() != null && other.getUserInfo() == null
            && origin.getScheme().equalsIgnoreCase(other.getScheme())
            && origin.getHost().equalsIgnoreCase(other.getHost()) && port(origin) == port(other);
    }

    private static int port(URI uri) {
        return uri.getPort() == -1 ? ("https".equalsIgnoreCase(uri.getScheme()) ? 443 : 80) : uri.getPort();
    }

    private static boolean privateAddress(String host) {
        return host.equalsIgnoreCase("localhost") || host.equals("[::1]") ||
            host.matches("(?:127|10)\\.[0-9]{1,3}\\.[0-9]{1,3}\\.[0-9]{1,3}") ||
            host.matches("192\\.168\\.[0-9]{1,3}\\.[0-9]{1,3}") ||
            host.matches("172\\.(?:1[6-9]|2[0-9]|3[01])\\.[0-9]{1,3}\\.[0-9]{1,3}");
    }
}

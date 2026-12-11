package org.foodbridge.mobile;

import java.net.URI;
import java.util.Locale;

final class BackendOrigin {
    private BackendOrigin() {}

    static URI parse(String input, boolean development) {
        URI uri = URI.create(input.trim());
        String scheme = uri.getScheme();
        String host = uri.getHost();
        if (host == null || uri.getUserInfo() != null || uri.getQuery() != null || uri.getFragment() != null
                || (!uri.getPath().isEmpty() && !uri.getPath().equals("/")) || uri.getPort() > 65535) {
            throw new IllegalArgumentException("Enter a server origin, including its scheme.");
        }
        if (!"https".equalsIgnoreCase(scheme)
                && !(development && "http".equalsIgnoreCase(scheme) && privateAddress(host))) {
            throw new IllegalArgumentException("Use HTTPS or a private development IP in a debug build.");
        }
        return URI.create(scheme.toLowerCase(Locale.ROOT) + "://" + uri.getRawAuthority().toLowerCase(Locale.ROOT));
    }

    static boolean contains(URI backend, URI candidate) {
        return backend != null && candidate.getHost() != null && candidate.getUserInfo() == null
            && backend.getScheme().equalsIgnoreCase(candidate.getScheme())
            && backend.getHost().equalsIgnoreCase(candidate.getHost())
            && effectivePort(backend) == effectivePort(candidate);
    }

    private static int effectivePort(URI uri) {
        return uri.getPort() >= 0 ? uri.getPort() : ("https".equalsIgnoreCase(uri.getScheme()) ? 443 : 80);
    }

    private static boolean privateAddress(String host) {
        if (host.equalsIgnoreCase("localhost")) return true;
        String[] parts = host.split("\\.", -1);
        if (parts.length != 4) return false;
        try {
            int a = Integer.parseInt(parts[0]);
            int b = Integer.parseInt(parts[1]);
            return a == 127 || a == 10 || a == 192 && b == 168 || a == 172 && b >= 16 && b <= 31;
        } catch (NumberFormatException error) {
            return false;
        }
    }
}

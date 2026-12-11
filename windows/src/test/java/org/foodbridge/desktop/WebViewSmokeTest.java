package org.foodbridge.desktop;

import javafx.application.Platform;
import javafx.scene.web.WebEngine;
import javafx.scene.web.WebView;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;

import java.util.concurrent.Callable;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class WebViewSmokeTest {
    private WebView view;

    @Test void loadsSharedFrontendAndSignsIn() throws Exception {
        String backend = System.getenv("FB_JAVAFX_TEST_URL");
        String email = System.getenv("FB_JAVAFX_TEST_EMAIL");
        String password = System.getenv("FB_JAVAFX_TEST_PASSWORD");
        Assumptions.assumeTrue(backend != null && email != null && password != null, "requires a running demo backend");
        Platform.startup(() -> Platform.setImplicitExit(false));
        try {
            WebEngine engine = fx(() -> {
                view = new WebView();
                WebEngine result = view.getEngine();
                result.load(backend);
                return result;
            });
            waitFor(engine,"document.querySelector('.hero h1') !== null && typeof Chart === 'function' && typeof L === 'object'");
            fx(() -> engine.executeScript("location.hash='#/login'"));
            waitFor(engine,"document.querySelector('#auth-form button[type=submit]') !== null");
            fx(() -> engine.executeScript("document.querySelector('[name=email]').value=" + quote(email)
                + ";document.querySelector('[name=password]').value=" + quote(password)
                + ";document.querySelector('#auth-form button[type=submit]').click()"));
            waitFor(engine,"location.hash === '#/dashboard' && document.querySelector('.dashboard-hero') !== null");
            assertEquals("Food donor", fx(() -> engine.executeScript("document.querySelector('.workspace-label').textContent")));
            fx(() -> engine.executeScript("location.hash='#/analytics'"));
            waitFor(engine,"document.querySelector('#month-chart') !== null && !!Chart.getChart(document.querySelector('#month-chart'))");
            waitFor(engine,"document.querySelector('.workbar [data-action=logout]') !== null");
            fx(() -> engine.executeScript("document.querySelector('.workbar [data-action=logout]').click()"));
            waitFor(engine,"location.hash === '#/login' && document.querySelector('#auth-form') !== null");
        } finally {
            Platform.exit();
        }
    }

    private static void waitFor(WebEngine engine,String expression) throws Exception {
        long end = System.nanoTime() + TimeUnit.SECONDS.toNanos(16);
        while (System.nanoTime() < end) {
            if (Boolean.TRUE.equals(fx(() -> engine.executeScript(expression)))) return;
            Thread.sleep(150);
        }
        Object body = fx(() -> engine.executeScript("document.body && document.body.innerText.slice(0,240)"));
        assertTrue(false, "Timed out for " + expression + " (" + body + ")");
    }

    private static String quote(String value) {
        return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'";
    }

    private static <T> T fx(Callable<T> request) throws Exception {
        FutureTask<T> operation = new FutureTask<>(request);
        Platform.runLater(operation);
        return operation.get(10,TimeUnit.SECONDS);
    }
}

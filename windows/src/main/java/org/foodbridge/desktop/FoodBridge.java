package org.foodbridge.desktop;

import javafx.animation.KeyFrame;
import javafx.animation.Timeline;
import javafx.application.Application;
import javafx.application.Platform;
import javafx.concurrent.Worker;
import javafx.geometry.Insets;
import javafx.geometry.Pos;
import javafx.scene.Scene;
import javafx.scene.control.Alert;
import javafx.scene.control.Button;
import javafx.scene.control.Label;
import javafx.scene.control.TextInputDialog;
import javafx.scene.image.Image;
import javafx.scene.input.KeyCode;
import javafx.scene.input.KeyCodeCombination;
import javafx.scene.input.KeyCombination;
import javafx.scene.layout.BorderPane;
import javafx.scene.layout.HBox;
import javafx.scene.layout.StackPane;
import javafx.scene.layout.VBox;
import javafx.scene.web.WebEngine;
import javafx.scene.web.WebView;
import javafx.stage.FileChooser;
import javafx.stage.Stage;
import javafx.util.Duration;

import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.events.EventTarget;
import java.io.File;
import java.net.CookieHandler;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.time.temporal.ChronoUnit;
import java.util.Objects;
import java.util.prefs.Preferences;

public final class FoodBridge extends Application {
    private static final String DEFAULT_ORIGIN = "http://127.0.0.1:8000";
    private final Preferences preferences = Preferences.userNodeForPackage(FoodBridge.class);
    private final CookieManager cookies = new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
    private final HttpClient client = HttpClient.newBuilder().cookieHandler(cookies)
        .connectTimeout(java.time.Duration.of(4, ChronoUnit.SECONDS)).followRedirects(HttpClient.Redirect.NEVER).build();
    private Stage stage;
    private URI backend;
    private Label connection, prompt;
    private WebView web;
    private WebEngine engine;
    private VBox splash;
    private Timeline monitor;
    private boolean backingAway;

    @Override public void start(Stage window) {
        stage = window;
        CookieHandler.setDefault(cookies);
        String address = getParameters().getNamed().getOrDefault("backend", preferences.get("origin", DEFAULT_ORIGIN));
        try { backend = BackendOrigin.parse(address); }
        catch (IllegalArgumentException error) { backend = BackendOrigin.parse(DEFAULT_ORIGIN); }

        web = new WebView();
        engine = web.getEngine();
        engine.setUserAgent(engine.getUserAgent() + " FoodBridge/1.0");
        engine.setCreatePopupHandler(features -> null);
        Label brand = new Label("Food Bridge");
        brand.setStyle("-fx-font-weight: bold; -fx-font-size: 17px; -fx-text-fill: white;");
        connection = new Label("Connecting");
        connection.setStyle("-fx-text-fill: #d4edbe;");
        Button back = new Button("Back");
        back.setOnAction(event -> goBack());
        Button retry = new Button("Reload");
        retry.setOnAction(event -> connect());
        Button settings = new Button("Connection settings");
        settings.setOnAction(event -> configure());
        HBox top = new HBox(12, brand, connection, back, retry, settings);
        top.setPadding(new Insets(9,14,9,14));
        top.setAlignment(Pos.CENTER_LEFT);
        top.setStyle("-fx-background-color: #173c2b;");

        prompt = new Label("Connecting to Food Bridge");
        prompt.setWrapText(true);
        Button reconnect = new Button("Retry");
        reconnect.setOnAction(event -> connect());
        splash = new VBox(16,prompt,reconnect);
        splash.setAlignment(Pos.CENTER);
        splash.setStyle("-fx-background-color: #f8f9f4; -fx-font-size: 17px;");
        StackPane body = new StackPane(web,splash);
        BorderPane layout = new BorderPane(body);
        layout.setTop(top);
        Scene scene = new Scene(layout,1200,820);
        scene.getAccelerators().put(new KeyCodeCombination(KeyCode.LEFT, KeyCombination.ALT_DOWN),this::goBack);
        scene.getAccelerators().put(new KeyCodeCombination(KeyCode.R, KeyCombination.CONTROL_DOWN),this::connect);
        scene.getAccelerators().put(new KeyCodeCombination(KeyCode.COMMA, KeyCombination.CONTROL_DOWN),this::configure);
        configureNavigation();
        window.setTitle("Food Bridge");
        try (var image = FoodBridge.class.getResourceAsStream("/foodbridge.png")) {
            if (image != null) window.getIcons().add(new Image(image));
        } catch (java.io.IOException ignored) {}
        window.setMinWidth(420);
        window.setMinHeight(460);
        window.setScene(scene);
        window.show();
        monitor = new Timeline(new KeyFrame(Duration.seconds(20), event -> checkHealth()));
        monitor.setCycleCount(Timeline.INDEFINITE);
        monitor.play();
        connect();
    }

    private void configureNavigation() {
        engine.locationProperty().addListener((property,before,next) -> {
            if (next == null || next.isBlank() || next.equals("about:blank") || backingAway) return;
            try {
                URI uri=URI.create(next);
                if (BackendOrigin.contains(backend,uri)) return;
            } catch (IllegalArgumentException ignored) {}
            backingAway = true;
            engine.getLoadWorker().cancel();
            Platform.runLater(() -> { backingAway = false; connect(); });
        });
        engine.getLoadWorker().stateProperty().addListener((property,old,status) -> {
            if (status == Worker.State.SUCCEEDED) {
                URI location = URI.create(engine.getLocation());
                if (BackendOrigin.contains(backend,location)) {
                    splash.setVisible(false);
                    connection.setText("Connected");
                    interceptLinks();
                }
            } else if (status == Worker.State.FAILED) {
                unavailable("Cannot connect to this Food Bridge backend.");
            }
        });
    }

    private void interceptLinks() {
        if (!(engine.getDocument() instanceof EventTarget target)) return;
        target.addEventListener("click",event -> {
            if (!(event.getTarget() instanceof Node node)) return;
            while (node != null && !(node instanceof Element element && element.getTagName().equalsIgnoreCase("a"))) {
                node = node.getParentNode();
            }
            if (!(node instanceof Element link)) return;
            final URI url;
            try { url = backend.resolve(link.getAttribute("href")); }
            catch (IllegalArgumentException error) { event.preventDefault(); return; }
            if (!BackendOrigin.contains(backend,url)) {
                event.preventDefault();
                if ("https".equals(url.getScheme()) && "www.openstreetmap.org".equals(url.getHost())) {
                    getHostServices().showDocument(url.toString());
                } else if ("tel".equals(url.getScheme()) && url.getRawSchemeSpecificPart().matches("(?:\\+91)?[6-9][0-9]{9}")) {
                    getHostServices().showDocument(url.toString());
                }
                return;
            }
            String path=url.getPath();
            if (path.startsWith("/api/v1/") && (path.endsWith(".csv") || path.endsWith(".txt")
                || path.endsWith("/document") || path.startsWith("/api/v1/admin/backups/"))) {
                event.preventDefault();
                saveDownload(url);
            }
        },true);
    }

    private void saveDownload(URI url) {
        FileChooser picker = new FileChooser();
        picker.setTitle("Save Food Bridge file");
        String name = url.getPath().substring(url.getPath().lastIndexOf('/') + 1);
        picker.setInitialFileName(name.equals("document") ? "verification-document" : name);
        File destination = picker.showSaveDialog(stage);
        if (destination == null) return;
        HttpRequest request = HttpRequest.newBuilder(url).timeout(java.time.Duration.ofSeconds(15)).GET().build();
        client.sendAsync(request,HttpResponse.BodyHandlers.ofInputStream()).whenComplete((response,error) -> {
            if (error != null) { showMessage("The download could not reach the server."); return; }
            try (var stream = response.body()) {
                if (response.statusCode() != 200) { showMessage("Open your Food Bridge session and try the download again."); return; }
                Files.copy(stream,destination.toPath(),java.nio.file.StandardCopyOption.REPLACE_EXISTING);
                showMessage("Saved " + destination.getName());
            } catch (java.io.IOException failure) { showMessage("The file could not be saved."); }
        });
    }

    private void showMessage(String message) {
        Platform.runLater(() -> new Alert(Alert.AlertType.INFORMATION,message).show());
    }

    private void connect() {
        connection.setText("Connecting");
        splash.setVisible(true);
        prompt.setText("Connecting to " + backend);
        engine.load(backend.toString() + "/");
        checkHealth();
    }

    private void checkHealth() {
        URI candidate = backend;
        HttpRequest check = HttpRequest.newBuilder(candidate.resolve("/api/v1/health"))
            .timeout(java.time.Duration.ofSeconds(5)).GET().build();
        client.sendAsync(check,HttpResponse.BodyHandlers.discarding()).whenComplete((result,error) -> Platform.runLater(() -> {
            if (!candidate.equals(backend)) return;
            if (error != null || result.statusCode() != 200) {
                connection.setText("Offline");
                if (splash.isVisible()) unavailable("Food Bridge is offline. Check your backend address and try again.");
            } else connection.setText("Connected");
        }));
    }

    private void unavailable(String message) {
        connection.setText("Offline");
        prompt.setText(message);
        splash.setVisible(true);
    }

    private void goBack() {
        if (engine.getHistory().getCurrentIndex() > 0) engine.getHistory().go(-1);
        else if (!splash.isVisible()) engine.executeScript("window.history.back()");
    }

    private void configure() {
        TextInputDialog dialog = new TextInputDialog(backend.toString());
        dialog.setTitle("Food Bridge connection");
        dialog.setHeaderText("Enter the Food Bridge backend origin");
        dialog.initOwner(stage);
        dialog.showAndWait().ifPresent(value -> {
            try {
                URI next = BackendOrigin.parse(value);
                if (!next.equals(backend)) cookies.getCookieStore().removeAll();
                backend = next;
                preferences.put("origin",next.toString());
                connect();
            } catch (IllegalArgumentException error) {
                showMessage(Objects.toString(error.getMessage(),"Enter a valid backend origin."));
            }
        });
    }

    @Override public void stop() { if (monitor != null) monitor.stop(); }
    public static void main(String[] args) { launch(args); }
}

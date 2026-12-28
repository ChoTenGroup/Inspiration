package top.choten.inspiration.lift;

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.util.Objects;
import java.util.logging.Logger;

final class PackHost implements AutoCloseable {
    private final HttpServer http;

    PackHost(LiftLab plugin) throws IOException {
        Logger logger = plugin.getLogger();
        byte[] archive;
        try (var file = Objects.requireNonNull(plugin.getResource("lift-lab-26.2.zip"))) {
            archive = file.readAllBytes();
        }
        http = HttpServer.create(new InetSocketAddress("127.0.0.1", 25673), 8);
        http.createContext("/lift.zip", request -> {
            try (request) {
                if (!"/lift.zip".equals(request.getRequestURI().getPath())
                        || !"GET".equals(request.getRequestMethod())) {
                    request.sendResponseHeaders(404, -1);
                    return;
                }
                request.getResponseHeaders().set("Content-Type", "application/zip");
                request.sendResponseHeaders(200, archive.length);
                request.getResponseBody().write(archive);
                logger.info("PACK served bytes=" + archive.length);
            }
        });
        http.start();
    }

    @Override public void close() { http.stop(0); }
}

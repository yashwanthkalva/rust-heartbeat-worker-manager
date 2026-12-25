import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse.BodyHandlers;
import java.time.Duration;

/** The same heartbeat in Java, run as a helper process beside the Python application. */
public class JavaHeartbeat {
    public static void main(String[] args) throws IOException {
        URI uri = URI.create(args[0] + "/refresh?ticket=" + args[1]);
        long ttlMillis = (long) (Double.parseDouble(args[2]) * 1000);
        Thread thread = new Thread(() -> renewLoop(uri, ttlMillis));
        thread.setDaemon(true);
        thread.start();
        System.in.readAllBytes(); // returns when the parent closes the pipe or dies
    }

    static void renewLoop(URI uri, long ttlMillis) {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofMillis(ttlMillis / 3))
                .POST(HttpRequest.BodyPublishers.noBody())
                .build();
        try {
            while (true) {
                long delay = ttlMillis / 10;
                try {
                    int status = client.send(request, BodyHandlers.discarding()).statusCode();
                    if (status == 410) return;
                    if (status == 200) delay = ttlMillis / 3;
                } catch (IOException e) {
                    // Retry after the shorter delay.
                }
                Thread.sleep(delay);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}

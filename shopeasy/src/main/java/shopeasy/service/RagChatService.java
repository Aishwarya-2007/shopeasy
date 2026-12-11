
package shopeasy.service;

import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

import java.util.Map;

@Service
public class RagChatService {

    private final RestClient restClient;

    public RagChatService() {
        this.restClient = RestClient.builder()
                .baseUrl("http://127.0.0.1:8000")
                .build();
    }

    public Map<String, Object> askQuestion(String question) {

        Map<String, String> request = Map.of(
                "question", question
        );

        Map response = restClient.post()
                .uri("/chat")
                .body(request)
                .retrieve()
                .body(Map.class);

        return response;
    }
}

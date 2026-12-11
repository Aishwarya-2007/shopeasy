
package shopeasy.controller;

import shopeasy.service.RagChatService;
import org.springframework.web.bind.annotation.*;
import java.util.Map;

@RestController
@RequestMapping("/api/chat")
@CrossOrigin(origins = "*")
public class ChatController {

    private final RagChatService ragChatService;

    public ChatController(RagChatService ragChatService) {
        this.ragChatService = ragChatService;
    }

    @PostMapping
    public Map<String, Object> askQuestion(
            @RequestBody Map<String, String> request) {

        String question = request.get("question");

        return ragChatService.askQuestion(question);
    }
}

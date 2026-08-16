import { useState } from "react";
import MessageBubble from "./MessageBubble.jsx";
import { sendChatMessage } from "../api/chatClient.js";

function getSessionId() {
  let sessionId = localStorage.getItem("session_id");
  if (!sessionId) {
    sessionId = crypto.randomUUID();
    localStorage.setItem("session_id", sessionId);
  }
  return sessionId;
}

export default function ChatWindow() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  async function handleSend() {
    const query = input.trim();
    if (!query || isLoading) return;

    setMessages((prev) => [...prev, { role: "user", text: query }]);
    setInput("");
    setIsLoading(true);

    try {
      const response = await sendChatMessage(getSessionId(), query);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: response.answer, citations: response.citations },
      ]);
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: "Something went wrong reaching the assistant. Please try again." },
      ]);
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="chat-window">
      <div className="message-list">
        {messages.map((message, i) => (
          <MessageBubble key={i} role={message.role} text={message.text} citations={message.citations} />
        ))}
        {isLoading && <div className="typing-indicator">Assistant is typing…</div>}
      </div>
      <div className="chat-input-row">
        <input
          type="text"
          value={input}
          placeholder="Ask about fees, account rules, or conduct policy…"
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleSend()}
        />
        <button onClick={handleSend} disabled={isLoading}>
          Send
        </button>
      </div>
    </div>
  );
}

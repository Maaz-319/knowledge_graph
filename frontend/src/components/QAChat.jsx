import { useState } from "react";
import { queryAnswer } from "../api";

export default function QAChat() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [loading, setLoading] = useState(false);

  async function ask(event) {
    event.preventDefault();
    if (!question.trim()) return;
    setLoading(true);
    try {
      const data = await queryAnswer(question, 8, true);
      setAnswer(data.answer || "No answer returned.");
    } catch (_err) {
      setAnswer("Query failed. Ensure API server is running.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <h2>QA</h2>
      <form onSubmit={ask} className="search-form">
        <textarea
          rows={3}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a RAG question"
        />
        <button type="submit" disabled={loading}>
          {loading ? "Thinking..." : "Ask"}
        </button>
      </form>
      <pre className="chunk">{answer || "No answer yet."}</pre>
    </div>
  );
}

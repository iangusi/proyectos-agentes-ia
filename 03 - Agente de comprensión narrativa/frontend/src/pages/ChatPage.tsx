import { useParams } from "react-router-dom";
import { ChatWindow } from "../components/ChatWindow";

export function ChatPage() {
  const { bookId = "" } = useParams<{ bookId: string }>();
  return (
    <div className="pagina pagina-chat">
      <div style={{ marginBottom: "1.5rem" }}>
        <h1>Chat con tu historia</h1>
        <p className="ayuda" style={{ margin: 0 }}>Pregunta lo que quieras sobre el libro</p>
      </div>
      <ChatWindow bookId={bookId} />
    </div>
  );
}

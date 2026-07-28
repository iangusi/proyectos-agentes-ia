import { useParams } from "react-router-dom";
import { ChatWindow } from "../components/ChatWindow";

export function ChatPage() {
  const { bookId = "" } = useParams<{ bookId: string }>();
  return (
    <div className="pagina">
      <h1>Chat sobre el libro</h1>
      <ChatWindow bookId={bookId} />
    </div>
  );
}

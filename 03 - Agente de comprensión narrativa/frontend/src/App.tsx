import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import { BarraLibro } from "./components/BarraLibro";
import { SidebarLibro } from "./components/SidebarLibro";
import { BibliotecaPage } from "./pages/BibliotecaPage";
import { ChatPage } from "./pages/ChatPage";
import { GrafoPage } from "./pages/GrafoPage";
import { LineaTiempoPage } from "./pages/LineaTiempoPage";
import { PersonajeDetallePage } from "./pages/PersonajeDetallePage";
import { PersonajesPage } from "./pages/PersonajesPage";
import { ProcesamientoPage } from "./pages/ProcesamientoPage";

function LayoutLibro() {
  return (
    <div className="layout-libro">
      <SidebarLibro />
      <div className="layout-libro-main">
        <BarraLibro />
        <main className="layout-libro-contenido">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<BibliotecaPage />} />
      <Route path="/libros/:bookId" element={<LayoutLibro />}>
        <Route index element={<Navigate to="linea-tiempo" replace />} />
        <Route path="procesamiento" element={<ProcesamientoPage />} />
        <Route path="linea-tiempo" element={<LineaTiempoPage />} />
        <Route path="personajes" element={<PersonajesPage />} />
        <Route path="personajes/:characterId" element={<PersonajeDetallePage />} />
        <Route path="grafo" element={<GrafoPage />} />
        <Route path="chat" element={<ChatPage />} />
      </Route>
    </Routes>
  );
}

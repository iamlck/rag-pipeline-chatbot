import { BrowserRouter, Routes, Route, NavLink } from "react-router-dom";
import ChatWindow from "./components/ChatWindow.jsx";
import ParsingSettings from "./components/ParsingSettings.jsx";
import ChunkingSettings from "./components/ChunkingSettings.jsx";
import EmbeddingSettings from "./components/EmbeddingSettings.jsx";

export default function App() {
  return (
    <BrowserRouter>
      <div className="app-shell">
        <header className="app-header">
          <span>Amazon Seller Support Assistant</span>
          <nav className="app-nav">
            <NavLink to="/" end className={({ isActive }) => (isActive ? "active" : "")}>
              Chat
            </NavLink>
            <NavLink
              to="/settings/parsing"
              className={({ isActive }) => (isActive ? "active" : "")}
            >
              Parsing settings
            </NavLink>
            <NavLink
              to="/settings/chunking"
              className={({ isActive }) => (isActive ? "active" : "")}
            >
              Chunking settings
            </NavLink>
            <NavLink
              to="/settings/embedding"
              className={({ isActive }) => (isActive ? "active" : "")}
            >
              Embedding settings
            </NavLink>
          </nav>
        </header>
        <Routes>
          <Route path="/" element={<ChatWindow />} />
          <Route path="/settings/parsing" element={<ParsingSettings />} />
          <Route path="/settings/chunking" element={<ChunkingSettings />} />
          <Route path="/settings/embedding" element={<EmbeddingSettings />} />
        </Routes>
      </div>
    </BrowserRouter>
  );
}

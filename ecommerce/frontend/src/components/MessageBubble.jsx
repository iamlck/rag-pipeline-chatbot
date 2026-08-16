import CitationChip from "./CitationChip.jsx";

export default function MessageBubble({ role, text, citations = [] }) {
  return (
    <div className={`message-bubble message-bubble--${role}`}>
      <p>{text}</p>
      {citations.length > 0 && (
        <div className="citation-row">
          {citations.map((citation, i) => (
            <CitationChip key={i} citation={citation} />
          ))}
        </div>
      )}
    </div>
  );
}

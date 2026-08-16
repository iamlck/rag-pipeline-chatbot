export default function CitationChip({ citation }) {
  return (
    <span className="citation-chip">
      {citation.source}
      {citation.page ? `, p.${citation.page}` : ""}
    </span>
  );
}

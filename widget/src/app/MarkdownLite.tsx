import type { ReactNode } from "react";

const LINK_RE = /\[([^\]]+)\]\(([^)\s]+)\)/g;
const BOLD_RE = /\*\*([^*]+)\*\*/g;
const SAFE_URL = /^(https?:\/\/|mailto:)/i;

export function renderInline(text: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  const linkParts: Array<{ text: string; url?: string }> = [];
  let last = 0;
  let match: RegExpExecArray | null;
  const linkPattern = new RegExp(LINK_RE.source, "g");
  while ((match = linkPattern.exec(text)) !== null) {
    if (match.index > last) linkParts.push({ text: text.slice(last, match.index) });
    if (SAFE_URL.test(match[2])) {
      linkParts.push({ text: match[1], url: match[2] });
    } else {
      linkParts.push({ text: match[0] });
    }
    last = match.index + match[0].length;
  }
  if (last < text.length) linkParts.push({ text: text.slice(last) });

  linkParts.forEach((part, partIndex) => {
    if (part.url) {
      nodes.push(
        <a
          key={`l-${partIndex}`}
          href={part.url}
          target="_blank"
          rel="noopener noreferrer nofollow"
        >
          {part.text}
        </a>,
      );
      return;
    }
    const boldPattern = new RegExp(BOLD_RE.source, "g");
    let boldLast = 0;
    let boldMatch: RegExpExecArray | null;
    const pieces: string[] = [];
    while ((boldMatch = boldPattern.exec(part.text)) !== null) {
      if (boldMatch.index > boldLast) pieces.push(part.text.slice(boldLast, boldMatch.index));
      pieces.push(`**${boldMatch[1]}**`);
      boldLast = boldMatch.index + boldMatch[0].length;
    }
    if (boldLast < part.text.length) pieces.push(part.text.slice(boldLast));
    pieces.forEach((piece, pieceIndex) => {
      if (piece.startsWith("**") && piece.endsWith("**") && piece.length > 4) {
        nodes.push(<strong key={`b-${partIndex}-${pieceIndex}`}>{piece.slice(2, -2)}</strong>);
      } else {
        nodes.push(piece);
      }
    });
  });
  return nodes;
}

export default function MarkdownLite({ text }: { text: string }) {
  const lines = (text || "").split(/\r?\n/);
  const blocks: ReactNode[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;
  let paragraph: string[] = [];

  const flushParagraph = () => {
    if (!paragraph.length) return;
    blocks.push(<p key={`p-${blocks.length}`}>{renderInline(paragraph.join(" "))}</p>);
    paragraph = [];
  };
  const flushList = () => {
    if (!list) return;
    const items = list.items.map((item, index) => <li key={index}>{renderInline(item)}</li>);
    blocks.push(
      list.ordered ? (
        <ol key={`l-${blocks.length}`}>{items}</ol>
      ) : (
        <ul key={`l-${blocks.length}`}>{items}</ul>
      ),
    );
    list = null;
  };

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) {
      flushParagraph();
      flushList();
      continue;
    }
    const unordered = /^[-*]\s+(.*)$/.exec(line);
    const ordered = /^\d+[.)]\s+(.*)$/.exec(line);
    if (unordered || ordered) {
      flushParagraph();
      const isOrdered = Boolean(ordered);
      if (!list || list.ordered !== isOrdered) {
        flushList();
        list = { ordered: isOrdered, items: [] };
      }
      list.items.push((unordered ?? ordered)![1]);
      continue;
    }
    flushList();
    paragraph.push(line);
  }
  flushParagraph();
  flushList();
  return <>{blocks}</>;
}

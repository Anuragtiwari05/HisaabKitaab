// SimpleMarkdown.tsx
// Job of this file: show the assistant's text with basic formatting:
// **bold**, bullet lists ("- item") and numbered lists ("1. item").
// We write this small version ourselves instead of adding a big library.
// It builds normal React elements (never raw HTML), so it is safe.

import type { ReactNode } from "react";

/** Turns **bold** parts of a line into <strong> elements. */
function renderInline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, index) =>
    part.startsWith("**") && part.endsWith("**") && part.length > 4 ? (
      <strong key={index}>{part.slice(2, -2)}</strong>
    ) : (
      part
    ),
  );
}

// A line that starts a list item: "- text", "* text" or "1. text"
const BULLET = /^\s*[-*]\s+(.*)$/;
const NUMBERED = /^\s*\d+[.)]\s+(.*)$/;

type Block = { kind: "p"; lines: string[] } | { kind: "ul" | "ol"; items: string[] };

/** Groups the lines of the text into paragraphs and lists. */
function parseBlocks(text: string): Block[] {
  const blocks: Block[] = [];
  for (const line of text.split("\n")) {
    const bullet = BULLET.exec(line);
    const numbered = NUMBERED.exec(line);
    const last = blocks[blocks.length - 1];

    if (bullet || numbered) {
      const kind = bullet ? "ul" : "ol";
      const item = (bullet ?? numbered)![1];
      if (last && last.kind === kind) last.items.push(item);
      else blocks.push({ kind, items: [item] });
    } else if (line.trim() === "") {
      // An empty line ends the current paragraph
      if (last && last.kind === "p" && last.lines.length > 0) blocks.push({ kind: "p", lines: [] });
    } else if (last && last.kind === "p") {
      last.lines.push(line);
    } else {
      blocks.push({ kind: "p", lines: [line] });
    }
  }
  return blocks.filter((block) => block.kind !== "p" || block.lines.length > 0);
}

export default function SimpleMarkdown({ text }: { text: string }) {
  return (
    <div className="space-y-2">
      {parseBlocks(text).map((block, index) => {
        if (block.kind === "p") {
          return (
            <p key={index} className="whitespace-pre-wrap break-words">
              {renderInline(block.lines.join("\n"))}
            </p>
          );
        }
        const List = block.kind === "ul" ? "ul" : "ol";
        return (
          <List key={index} className={`space-y-1 pl-5 ${block.kind === "ul" ? "list-disc" : "list-decimal"}`}>
            {block.items.map((item, itemIndex) => (
              <li key={itemIndex} className="break-words">
                {renderInline(item)}
              </li>
            ))}
          </List>
        );
      })}
    </div>
  );
}

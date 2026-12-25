import { Fragment, type ReactNode } from "react";

// Render emphasis as React nodes, never as HTML. A single pair of asterisks
// is also bold because models frequently use it for emphasis in Indonesian.
export function AIText({ text }: { text: string }) {
  const tokens: ReactNode[] = [];
  const pattern = /\\([*`\\])|(`+)([^`\n]+)\2|(?<![\w*])\*\*(?!\s)([^*\n]*?\S)\*\*(?![\w*])|(?<![\w*])\*(?!\s)([^*\n]*?\S)\*(?![\w*])/g;
  let end = 0;
  for (const match of text.matchAll(pattern)) {
    const start = match.index;
    if (start > end) tokens.push(text.slice(end, start));
    if (match[1]) tokens.push(match[1]);
    else if (match[3]) tokens.push(<code key={start}>{match[3]}</code>);
    else tokens.push(<strong key={start}>{match[4] ?? match[5]}</strong>);
    end = start + match[0].length;
  }
  if (end < text.length) tokens.push(text.slice(end));
  return <span className="ai-text"><Fragment>{tokens}</Fragment></span>;
}

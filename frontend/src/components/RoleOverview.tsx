import React, { useMemo } from 'react';

type OverviewBlock =
  | { type: 'heading'; text: string }
  | { type: 'paragraph'; segments: InlineSegment[] }
  | { type: 'list'; items: InlineSegment[][] };

type InlineSegment = { text: string; bold?: boolean };

function decodeHtmlEntities(input: string): string {
  const parser = new DOMParser();
  let cur = input;
  // Decode up to 2 passes for double-escaped ATS feeds (e.g. &amp;lt;p&amp;gt; / &lt;p&gt;)
  for (let i = 0; i < 2; i++) {
    const doc = parser.parseFromString(cur, 'text/html');
    const decoded = doc.documentElement.textContent || '';
    if (decoded === cur) break;
    cur = decoded;
  }
  return cur;
}

function collectInline(node: Node, bold = false): InlineSegment[] {
  const out: InlineSegment[] = [];
  node.childNodes.forEach((child) => {
    if (child.nodeType === Node.TEXT_NODE) {
      const txt = (child.textContent || '').replace(/\u00a0/g, ' ');
      if (txt) out.push({ text: txt, bold });
    } else if (child.nodeType === Node.ELEMENT_NODE) {
      const el = child as HTMLElement;
      const tag = el.tagName.toLowerCase();
      if (tag === 'script' || tag === 'style' || tag === 'noscript') return;
      if (tag === 'br') {
        out.push({ text: '\n', bold: false });
        return;
      }
      const isBold = bold || tag === 'strong' || tag === 'b';
      out.push(...collectInline(el, isBold));
    }
  });
  return mergeSegments(out);
}

function mergeSegments(segs: InlineSegment[]): InlineSegment[] {
  const merged: InlineSegment[] = [];
  for (const s of segs) {
    const cleaned = s.text.replace(/[ \t]{2,}/g, ' ');
    if (!cleaned) continue;
    const prev = merged[merged.length - 1];
    if (prev && Boolean(prev.bold) === Boolean(s.bold)) {
      prev.text += cleaned;
    } else {
      merged.push({ text: cleaned, bold: s.bold });
    }
  }
  return merged;
}

function plainTextOf(segs: InlineSegment[]): string {
  return segs
    .map((s) => s.text)
    .join('')
    .replace(/\s+/g, ' ')
    .trim();
}

function isRequisitionNoise(text: string): boolean {
  // Filter tiny ATS requisition codes like "P-1619", "REQ-12345", "JR10492"
  return /^(?:P|R|JR|REQ|JOB|ID)[-\s]?\d{3,8}$/i.test(text.trim());
}

function parseHtmlOverview(raw: string): OverviewBlock[] {
  const parser = new DOMParser();
  // If HTML tags themselves were escaped (&lt;p&gt;), unwrap first
  const sourceHtml = /<\s*(?:p|div|ul|ol|li|h[1-6]|br|strong|b)\b/i.test(raw)
    ? raw
    : decodeHtmlEntities(raw);

  const doc = parser.parseFromString(sourceHtml, 'text/html');
  const blocks: OverviewBlock[] = [];

  const pushParagraph = (segs: InlineSegment[]) => {
    const txt = plainTextOf(segs);
    if (!txt || txt === ':' || isRequisitionNoise(txt)) return;

    // Detect standalone bold paragraph acting as a section heading
    const allBold = segs.every((s) => s.bold || /^[\s:•\-–—]+$/.test(s.text));
    if (allBold && txt.length <= 80) {
      blocks.push({ type: 'heading', text: txt.replace(/:+$/, '').trim() });
      return;
    }

    // Handle embedded newlines inside a paragraph
    const hasNewline = segs.some((s) => s.text.includes('\n'));
    if (!hasNewline) {
      blocks.push({ type: 'paragraph', segments: segs });
      return;
    }

    const lines: InlineSegment[][] = [[]];
    for (const s of segs) {
      const parts = s.text.split('\n');
      parts.forEach((part, idx) => {
        if (idx > 0) lines.push([]);
        if (part) lines[lines.length - 1].push({ text: part, bold: s.bold });
      });
    }

    let listBuf: InlineSegment[][] = [];
    const flushList = () => {
      if (listBuf.length) {
        blocks.push({ type: 'list', items: listBuf });
        listBuf = [];
      }
    };
    for (const ln of lines) {
      const lt = plainTextOf(ln);
      if (!lt || isRequisitionNoise(lt)) continue;
      if (/^[•\-*▪▸]\s+/.test(lt)) {
        const stripped = ln.map((seg, i) =>
          i === 0 ? { ...seg, text: seg.text.replace(/^\s*[•\-*▪▸]\s+/, '') } : seg
        );
        listBuf.push(stripped);
      } else {
        flushList();
        blocks.push({ type: 'paragraph', segments: ln });
      }
    }
    flushList();
  };

  const walk = (container: HTMLElement) => {
    container.childNodes.forEach((child) => {
      if (child.nodeType === Node.TEXT_NODE) {
        const txt = (child.textContent || '').replace(/\u00a0/g, ' ').trim();
        if (txt && !isRequisitionNoise(txt)) {
          blocks.push({ type: 'paragraph', segments: [{ text: txt }] });
        }
        return;
      }
      if (child.nodeType !== Node.ELEMENT_NODE) return;
      const el = child as HTMLElement;
      const tag = el.tagName.toLowerCase();
      if (tag === 'script' || tag === 'style' || tag === 'noscript' || tag === 'svg' || tag === 'img') return;

      if (/^h[1-6]$/.test(tag)) {
        const txt = (el.textContent || '').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
        if (txt) blocks.push({ type: 'heading', text: txt.replace(/:+$/, '') });
        return;
      }

      if (tag === 'ul' || tag === 'ol') {
        const items: InlineSegment[][] = [];
        el.querySelectorAll(':scope > li').forEach((li) => {
          const segs = collectInline(li);
          if (plainTextOf(segs)) items.push(segs);
        });
        if (items.length) blocks.push({ type: 'list', items });
        return;
      }

      if (tag === 'p') {
        pushParagraph(collectInline(el));
        return;
      }

      // Container tags (div, section, article, span) — recurse if containing block nodes
      if (el.querySelector('p, ul, ol, h1, h2, h3, h4, h5, h6, div, section, article')) {
        walk(el);
      } else {
        pushParagraph(collectInline(el));
      }
    });
  };

  walk(doc.body);
  return blocks;
}

function parsePlainOverview(raw: string): OverviewBlock[] {
  const cleaned = raw
    .replace(/\u00a0/g, ' ')
    .replace(/&amp;/gi, '&')
    .replace(/&nbsp;/gi, ' ')
    .replace(/&quot;/gi, '"')
    .replace(/&#39;/gi, "'")
    .replace(/\r\n/g, '\n');

  const lines = cleaned.split('\n');
  const blocks: OverviewBlock[] = [];
  let listBuf: InlineSegment[][] = [];

  const flushList = () => {
    if (listBuf.length) {
      blocks.push({ type: 'list', items: listBuf });
      listBuf = [];
    }
  };

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line || isRequisitionNoise(line)) {
      flushList();
      continue;
    }

    if (/^(?:[•\-*▪▸]|\d+[.)])\s+/.test(line)) {
      const body = line.replace(/^(?:[•\-*▪▸]|\d+[.)])\s+/, '');
      const colonIdx = body.indexOf(':');
      if (colonIdx > 2 && colonIdx < 42) {
        listBuf.push([
          { text: body.slice(0, colonIdx + 1), bold: true },
          { text: body.slice(colonIdx + 1) },
        ]);
      } else {
        listBuf.push([{ text: body }]);
      }
      continue;
    }

    flushList();
    if (line.length <= 64 && (line.endsWith(':') || /^[A-Z][A-Za-z &/\-]{2,48}$/.test(line))) {
      blocks.push({ type: 'heading', text: line.replace(/:+$/, '') });
    } else {
      blocks.push({ type: 'paragraph', segments: [{ text: line }] });
    }
  }
  flushList();
  return blocks;
}

export default function RoleOverview({ description }: { description: string | null | undefined }) {
  const blocks = useMemo<OverviewBlock[]>(() => {
    const raw = (description || '').trim();
    if (!raw) return [];
    const looksHtml =
      /<\s*\/?\s*(?:p|div|ul|ol|li|h[1-6]|br|strong|b|em|a|span)\b/i.test(raw) ||
      /&lt;\s*\/?\s*(?:p|div|ul|ol|li|h[1-6]|br|strong|b)\b/i.test(raw);
    const parsed = looksHtml ? parseHtmlOverview(raw) : parsePlainOverview(raw);
    return parsed.length ? parsed : parsePlainOverview(decodeHtmlEntities(raw));
  }, [description]);

  if (!blocks.length) {
    return (
      <div className="p-4 rounded-xl bg-[#F6F4EE] border border-[#141414]/10 text-sm text-[#5C5850]">
        Visit the official career page for the complete job description.
      </div>
    );
  }

  return (
    <div className="p-5 rounded-xl bg-[#F6F4EE] border border-[#141414]/10 text-[13.5px] text-[#2F2D28] leading-relaxed space-y-3">
      {blocks.map((block, idx) => {
        if (block.type === 'heading') {
          return (
            <h4
              key={idx}
              className="text-[13px] font-bold text-[#14533C] tracking-tight pt-2 first:pt-0 border-b border-[#141414]/8 pb-1"
            >
              {block.text}
            </h4>
          );
        }
        if (block.type === 'list') {
          return (
            <ul key={idx} className="space-y-1.5 pl-4 list-disc marker:text-[#1A5D47]">
              {block.items.map((segs, j) => (
                <li key={j} className="pl-1">
                  {segs.map((s, k) =>
                    s.bold ? (
                      <strong key={k} className="font-semibold text-[#141414]">
                        {s.text}
                      </strong>
                    ) : (
                      <React.Fragment key={k}>{s.text}</React.Fragment>
                    )
                  )}
                </li>
              ))}
            </ul>
          );
        }
        return (
          <p key={idx} className="break-words">
            {block.segments.map((s, k) =>
              s.bold ? (
                <strong key={k} className="font-semibold text-[#141414]">
                  {s.text}
                </strong>
              ) : (
                <React.Fragment key={k}>{s.text}</React.Fragment>
              )
            )}
          </p>
        );
      })}
    </div>
  );
}

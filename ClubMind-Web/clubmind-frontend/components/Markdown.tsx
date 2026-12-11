"use client";

import React from "react";

/**
 * 网页端 Markdown 渲染器（零外部依赖）。
 *
 * 覆盖 LLM 回复里真实出现的语法：标题、段落、无序/有序/嵌套列表、中文圆点列表、
 * 表格、引用块、分隔线、代码块、行内代码、粗体/斜体/删除线、链接与裸链接。
 * 早期版本只处理标题/粗体/简单列表，导致表格与引用被拼成一段带 | 和 > 的原文，
 * 看起来像「没渲染成自然语言」。这里统一做块级解析并清理残留标记。
 */

type ListLine = { indent: number; ordered: boolean; content: string };
type ListNode = { ordered: boolean; content: string; children: ListNode[] };

/** 兼容后端/演示数据里的字面量 \n、\t，以及全角空格 */
function normalize(text: string): string {
  return (text || "")
    .replace(/\r\n?/g, "\n")
    .replace(/\\n/g, "\n")
    .replace(/\\t/g, "  ")
    .replace(/\u00a0/g, " ")
    .replace(/\uFEFF/g, "");
}

/** 清理没有被成对解析掉的 markdown 残留符号，让纯文本读起来像自然语言 */
function cleanPlain(text: string): string {
  return text
    .replace(/\*\*/g, "")
    .replace(/__/g, "")
    .replace(/(^|[^`])`(?=[^`]*$)/g, "$1")
    .replace(/~~/g, "");
}

/** 注意：必须是无 g 标志的模式，每次 inline() 单独实例化。
 * 全局正则的 lastIndex 会被递归调用重置，造成死循环 / OOM。 */
const INLINE_PATTERN = /(\*\*[^*\n]+\*\*|__[^_\n]+__|`[^`\n]+`|~~[^~\n]+~~|\[[^\]\n]+\]\([^)\s]+\)|https?:\/\/[^\s<>()]+|\*[^*\n]+\*)/;

/** 行内元素：粗体、斜体、行内码、删除线、链接、裸链接 */
function inline(text: string, key: string): React.ReactNode[] {
  const parts: React.ReactNode[] = [];
  let last = 0;
  let m: RegExpExecArray | null;
  let i = 0;
  const re = new RegExp(INLINE_PATTERN.source, "g");
  while ((m = re.exec(text))) {
    if (m.index > last) parts.push(cleanPlain(text.slice(last, m.index)));
    const token = m[0];
    const k = `${key}-i${i++}`;
    if (token.startsWith("**")) {
      parts.push(<strong key={k}>{inline(token.slice(2, -2), k)}</strong>);
    } else if (token.startsWith("__")) {
      parts.push(<strong key={k}>{inline(token.slice(2, -2), k)}</strong>);
    } else if (token.startsWith("`")) {
      parts.push(<code key={k}>{token.slice(1, -1)}</code>);
    } else if (token.startsWith("~~")) {
      parts.push(<del key={k}>{inline(token.slice(2, -2), k)}</del>);
    } else if (token.startsWith("[")) {
      const link = token.match(/^\[([^\]]+)\]\(([^)\s]+)\)$/);
      const href = link?.[2] ?? "";
      if (/^(https?:\/\/|mailto:|\/)/i.test(href)) {
        parts.push(<a key={k} href={href} target="_blank" rel="noreferrer noopener">{inline(link![1], k)}</a>);
      } else {
        parts.push(cleanPlain(link?.[1] ?? token));
      }
    } else if (token.startsWith("http")) {
      // 中文句号/逗号常被正则吞进裸链接，拆出来还原成正文
      const clean = token.replace(/[，。、；：！？,.;:!?）)\]]+$/, "");
      const suffix = token.slice(clean.length);
      parts.push(<a key={k} href={clean} target="_blank" rel="noreferrer noopener">{clean}</a>);
      if (suffix) parts.push(suffix);
    } else {
      parts.push(<em key={k}>{inline(token.slice(1, -1), k)}</em>);
    }
    last = m.index + token.length;
  }
  if (last < text.length) parts.push(cleanPlain(text.slice(last)));
  return parts;
}

function splitTableRow(line: string): string[] {
  return line.trim().replace(/^\||\|$/g, "").split("|").map(c => c.trim());
}

function isTableSeparator(line: string): boolean {
  return line.includes("|") && line.includes("-") && /^[\s|:-]+$/.test(line.trim());
}

const HEADING_RE = /^\s*(#{1,6})\s+(.*?)\s*#*\s*$/;
const HR_RE = /^\s*(?:-{3,}|\*{3,}|_{3,})\s*$/;
const QUOTE_RE = /^\s*>\s?(.*)$/;
const LIST_RE = /^(\s*)([-*•·◦]|\d+[.、)])\s+(.*)$/;
const FENCE_RE = /^\s*```/;

function renderListTree(nodes: ListNode[], key: string): React.ReactNode[] {
  const groups: { ordered: boolean; items: ListNode[] }[] = [];
  for (const node of nodes) {
    const tail = groups[groups.length - 1];
    if (tail && tail.ordered === node.ordered) tail.items.push(node);
    else groups.push({ ordered: node.ordered, items: [node] });
  }
  return groups.map((group, gi) => {
    const lis = group.items.map((node, li) => (
      <li key={`${key}-g${gi}-l${li}`}>
        {inline(node.content, `${key}-g${gi}-l${li}`)}
        {node.children.length > 0 && renderListTree(node.children, `${key}-g${gi}-l${li}-c`)}
      </li>
    ));
    const Tag = group.ordered ? "ol" : "ul";
    return <Tag key={`${key}-g${gi}`}>{lis}</Tag>;
  });
}

/** 把扁平的缩进行列表还原成树，支持「1. 标题 /   - 子项」这类嵌套 */
function buildListTree(lines: ListLine[]): ListNode[] {
  const roots: ListNode[] = [];
  const stack: { indent: number; node: ListNode }[] = [];
  for (const line of lines) {
    const node: ListNode = { ordered: line.ordered, content: line.content, children: [] };
    while (stack.length && stack[stack.length - 1].indent >= line.indent) stack.pop();
    if (stack.length) stack[stack.length - 1].node.children.push(node);
    else roots.push(node);
    stack.push({ indent: line.indent, node });
  }
  return roots;
}

function isBlockStart(line: string): boolean {
  return HEADING_RE.test(line) || HR_RE.test(line) || QUOTE_RE.test(line)
    || LIST_RE.test(line) || FENCE_RE.test(line) || !line.trim();
}

function renderBlocks(lines: string[], key: string): React.ReactNode[] {
  const blocks: React.ReactNode[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];

    // 代码块
    if (FENCE_RE.test(line)) {
      const lang = line.trim().slice(3).trim();
      const buf: string[] = [];
      i++;
      while (i < lines.length && !FENCE_RE.test(lines[i])) buf.push(lines[i++]);
      if (i < lines.length) i++;
      blocks.push(<pre key={`${key}-pre${i}`} data-lang={lang || undefined}><code>{buf.join("\n")}</code></pre>);
      continue;
    }

    if (!line.trim()) { i++; continue; }

    // 表格：当前行含 | 且下一行是 |---|---| 分隔行
    if (line.includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1])) {
      const headers = splitTableRow(line);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].includes("|") && lines[i].trim()) {
        rows.push(splitTableRow(lines[i]));
        i++;
      }
      blocks.push(
        <div className="md-table-wrap" key={`${key}-tbl${i}`}>
          <table>
            <thead><tr>{headers.map((h, hi) => <th key={hi}>{inline(h, `${key}-th${hi}`)}</th>)}</tr></thead>
            <tbody>
              {rows.map((row, ri) => (
                <tr key={ri}>
                  {headers.map((_, ci) => <td key={ci}>{inline(row[ci] ?? "", `${key}-td${ri}-${ci}`)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    // 分隔线
    if (HR_RE.test(line)) { blocks.push(<hr key={`${key}-hr${i}`} />); i++; continue; }

    // 标题
    const heading = line.match(HEADING_RE);
    if (heading) {
      const level = Math.min(heading[1].length, 4);
      const Tag = (`h${level}` as "h1" | "h2" | "h3" | "h4");
      blocks.push(<Tag key={`${key}-h${i}`}>{inline(heading[2], `${key}-h${i}`)}</Tag>);
      i++;
      continue;
    }

    // 引用块（连续 > 行递归渲染内部结构）
    if (QUOTE_RE.test(line)) {
      const quoted: string[] = [];
      while (i < lines.length && QUOTE_RE.test(lines[i])) {
        quoted.push(lines[i].match(QUOTE_RE)![1]);
        i++;
      }
      blocks.push(<blockquote key={`${key}-q${i}`}>{renderBlocks(quoted, `${key}-q${i}`)}</blockquote>);
      continue;
    }

    // 列表（含嵌套）
    if (LIST_RE.test(line)) {
      const items: ListLine[] = [];
      while (i < lines.length) {
        const m = lines[i].match(LIST_RE);
        if (m) {
          items.push({
            indent: m[1].replace(/\t/g, "  ").length,
            ordered: /^\d/.test(m[2]),
            content: m[3],
          });
          i++;
        } else if (items.length && /^\s{2,}\S/.test(lines[i]) && !isBlockStart(lines[i])) {
          // 仅缩进的折行才算列表项续写，避免把后面的正文吞进最后一项
          items[items.length - 1].content += " " + lines[i].trim();
          i++;
        } else break;
      }
      blocks.push(...renderListTree(buildListTree(items), `${key}-list${i}`));
      continue;
    }

    // 普通段落：连续非块级行合并，markdown 硬换行（行尾两空格）保留
    const para: string[] = [];
    while (i < lines.length && lines[i].trim() && !isBlockStart(lines[i])) {
      const raw = lines[i].trimEnd();
      para.push(raw.endsWith("  ") ? raw.trimEnd() + "\n" : raw.trim());
      i++;
    }
    if (para.length === 0) { i++; continue; }
    blocks.push(<p key={`${key}-p${i}`}>{inline(para.join(" "), `${key}-p${i}`)}</p>);
  }
  return blocks;
}

export default function Markdown({ text }: { text: string }) {
  const lines = normalize(text).split("\n");
  return <div className="md">{renderBlocks(lines, "md")}</div>;
}

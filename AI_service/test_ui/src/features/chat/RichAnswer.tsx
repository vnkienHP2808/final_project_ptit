import { Children, cloneElement, isValidElement, type ReactNode } from "react";
import Markdown from "react-markdown";
import type { Citation } from "../../api/client";

export function RichAnswer({
  text,
  citations,
  onCitation,
}: {
  text: string;
  citations: Citation[];
  onCitation: (c: Citation) => void;
}) {
  function withSources(children: ReactNode): ReactNode {
    return Children.map(children, (child) => {
      if (typeof child === "string")
        return child.split(/(\[C\d+\])/g).map((part, i) => {
          const citation = citations.find((c) => `[${c.label}]` === part);
          return citation ? (
            <button
              key={i}
              className="inline-citation"
              onClick={() => onCitation(citation)}
              aria-label={`Mở nguồn ${citation.label}`}
            >
              {citation.label}
            </button>
          ) : (
            part
          );
        });
      if (
        isValidElement<{ children?: ReactNode }>(child) &&
        child.type !== "code"
      )
        return cloneElement(child, {}, withSources(child.props.children));
      return child;
    });
  }
  return (
    <div className="answer-text">
      <Markdown
        skipHtml
        allowedElements={[
          "p",
          "strong",
          "em",
          "ul",
          "ol",
          "li",
          "a",
          "code",
          "pre",
          "blockquote",
          "hr",
          "br",
          "h1",
          "h2",
          "h3",
          "h4",
        ]}
        unwrapDisallowed
        components={{
          p: ({ children }) => <p>{withSources(children)}</p>,
          li: ({ children }) => <li>{withSources(children)}</li>,
          a: ({ children }) => <span>{withSources(children)}</span>,
        }}
      >
        {text}
      </Markdown>
    </div>
  );
}

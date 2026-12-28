import type { ReactNode } from "react";

export default function FeedbackLink({ children, className }: { children: ReactNode; className: string }) {
  return (
    <a
      href="https://forms.gle/Z4fpVrykjzJPihB86"
      target="_blank"
      rel="noopener noreferrer"
      title="Share feedback in Google Forms (opens in a new tab)"
      className={className}
    >
      {children}
      <span className="sr-only"> (opens in a new tab)</span>
    </a>
  );
}

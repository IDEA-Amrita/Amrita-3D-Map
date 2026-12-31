export interface Maker {
  /** Stable slug used for React keys and future photo filenames in public/makers/<slug>.jpg */
  slug: string;
  name: string;
  initials: string;
  role: string;
  focus: string;
  githubHandle: string;
  githubUrl: string;
  /** Muted background gradient tones for the monogram card until a portrait photo is added. */
  monogramBg: string;
  /** Subtle geometric rule color inside the monogram card. */
  monogramAccent: string;
  /**
   * Optional portrait path relative to `web/public/`.
   * To replace a monogram with a real photo: drop the image at `web/public/makers/<slug>.jpg`
   * and set `photo: "/makers/<slug>.jpg"` on that entry.
   */
  photo?: string;
}

export const IDEA_CLUB = {
  name: "iDEA",
  fullName: "Integrated Development Environment of Amrita",
  tagline: "Built at iDEA",
  logoSrc: "/images/idea-logo.jpg",
  githubUrl: "https://github.com/IDEA-Amrita",
  repoUrl: "https://github.com/IDEA-Amrita/Amrita-3D-Map",
  feedbackUrl: "https://forms.gle/Z4fpVrykjzJPihB86",
} as const;

export const MAKERS: readonly Maker[] = [
  {
    slug: "shashank",
    name: "Shashank Sivakumar",
    initials: "SS",
    role: "Project Lead",
    focus: "3D architecture, AI campus guide, mobile UX, and full-stack integration.",
    githubHandle: "stea1thy",
    githubUrl: "https://github.com/stea1thy",
    monogramBg: "linear-gradient(145deg, #7D1737 0%, #520D24 100%)",
    monogramAccent: "rgba(255, 224, 232, 0.22)",
  },
  {
    slug: "gowshik",
    name: "Gowshik",
    initials: "G",
    role: "3D Landmarks & Capture",
    focus: "On-site campus photography, AB-1 and AB-2 gardens, Central Library, and ASB accuracy.",
    githubHandle: "gowshik-cyber7",
    githubUrl: "https://github.com/gowshik-cyber7",
    monogramBg: "linear-gradient(145deg, #354A59 0%, #22303B 100%)",
    monogramAccent: "rgba(214, 229, 240, 0.22)",
  },
  {
    slug: "nambi",
    name: "Nambi Prasanna",
    initials: "NP",
    role: "Campus Grounds & Perimeter",
    focus: "Compound walls, boundary architecture, hostel precincts, and campus landscaping.",
    githubHandle: "Nambi25",
    githubUrl: "https://github.com/Nambi25",
    monogramBg: "linear-gradient(145deg, #875F46 0%, #5C3E2D 100%)",
    monogramAccent: "rgba(246, 227, 212, 0.24)",
  },
  {
    slug: "yashas",
    name: "Yashas",
    initials: "Y",
    role: "Rendering & Performance",
    focus: "On-demand WebGL rendering, static mesh batching, and frame-rate optimization.",
    githubHandle: "CyberChuck14",
    githubUrl: "https://github.com/CyberChuck14",
    monogramBg: "linear-gradient(145deg, #345A4D 0%, #213B32 100%)",
    monogramAccent: "rgba(212, 238, 227, 0.22)",
  },
  {
    slug: "nikhil",
    name: "Nikhil",
    initials: "N",
    role: "3D Buildings & Venues",
    focus: "AB-3 forecourt, Main Sports Ground, Kalari Hall, CIR, and Guest House models.",
    githubHandle: "Nikhil-Siva",
    githubUrl: "https://github.com/Nikhil-Siva",
    monogramBg: "linear-gradient(145deg, #91672E 0%, #63441B 100%)",
    monogramAccent: "rgba(249, 232, 200, 0.24)",
  },
  {
    slug: "hanshith",
    name: "Hanshith",
    initials: "H",
    role: "Roads & Graphics Pipeline",
    focus: "Hostel road networks, graphics quality presets, tree LODs, and raycast speed.",
    githubHandle: "hanshith1",
    githubUrl: "https://github.com/hanshith1",
    monogramBg: "linear-gradient(145deg, #3C416C 0%, #252949 100%)",
    monogramAccent: "rgba(219, 222, 248, 0.22)",
  },
];

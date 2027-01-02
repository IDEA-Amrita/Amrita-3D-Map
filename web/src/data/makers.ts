export interface Maker {
  /** Stable slug used as the React key */
  slug: string;
  name: string;
  rollNumber: string;
  role: string;
  focus: string;
  githubHandle: string;
  githubUrl: string;
}

export const IDEA_CLUB = {
  name: "iDEA",
  fullName: "Integrated Development Environment of Amrita",
  tagline: "Built at iDEA",
  logoSrc: "/images/idea-logo.jpg",
  feedbackUrl: "https://forms.gle/Z4fpVrykjzJPihB86",
} as const;

export const MAKERS: readonly Maker[] = [
  {
    slug: "shashank",
    name: "Shashank Sivakumar",
    rollNumber: "CB.SC.U4CSE25655",
    role: "Project Lead",
    focus: "3D architecture, AI campus guide, mobile UX, and full-stack integration.",
    githubHandle: "stea1thy",
    githubUrl: "https://github.com/stea1thy",
  },
  {
    slug: "gowshik",
    name: "Gowshik Raam R T",
    rollNumber: "CB.SC.U4CSE25622",
    role: "3D Landmarks & Capture",
    focus: "On-site campus photography, AB-1 and AB-2 gardens, Central Library, and ASB accuracy.",
    githubHandle: "gowshik-cyber7",
    githubUrl: "https://github.com/gowshik-cyber7",
  },
  {
    slug: "nambi",
    name: "Nambi Prasanna B",
    rollNumber: "CB.SC.U4CSE25641",
    role: "Campus Grounds & Perimeter",
    focus: "Compound walls, boundary architecture, hostel precincts, and campus landscaping.",
    githubHandle: "Nambi25",
    githubUrl: "https://github.com/Nambi25",
  },
  {
    slug: "yashas",
    name: "Yashas Senthil Kumar",
    rollNumber: "CB.SC.U4CSE25464",
    role: "Rendering & Performance",
    focus: "On-demand WebGL rendering, static mesh batching, and frame-rate optimization.",
    githubHandle: "CyberChuck14",
    githubUrl: "https://github.com/CyberChuck14",
  },
  {
    slug: "nikhil",
    name: "Nikhil Sivakumar",
    rollNumber: "CB.SC.U4CSE25442",
    role: "Navigation & 3D Venues",
    focus: "Directions, live location, search, sharing, tours, and AB\u20113, CIR and sports ground models.",
    githubHandle: "Nikhil-Siva",
    githubUrl: "https://github.com/Nikhil-Siva",
  },
  {
    slug: "hanshith",
    name: "Dhullipalla Hanshith",
    rollNumber: "CB.SC.U4CSE25616",
    role: "Roads & Graphics Pipeline",
    focus: "Hostel road networks, graphics quality presets, tree LODs, and raycast speed.",
    githubHandle: "hanshith1",
    githubUrl: "https://github.com/hanshith1",
  },
];

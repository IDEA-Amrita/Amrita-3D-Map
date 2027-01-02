import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { IDEA_CLUB, MAKERS } from "@/data/makers";

export const metadata: Metadata = {
  title: "Meet the Makers | Amrita Campus 3D Map",
  description:
    "Meet the six student builders behind the Amrita Vishwa Vidyapeetham Coimbatore 3D Campus Map, built at iDEA.",
};

const COLUMN = "mx-auto w-full max-w-4xl px-6 sm:px-10";
const FOCUS = "rounded-sm focus-visible:outline-2 focus-visible:outline-offset-4";
const LINK = `underline decoration-1 underline-offset-4 ${FOCUS}`;

export default function MakersPage() {
  return (
    <div data-scrollable-page="" className="flex min-h-dvh flex-col bg-white text-[#1A1417]">
      <header className={`${COLUMN} pt-[calc(env(safe-area-inset-top)+1.25rem)]`}>
        <Link
          href="/"
          className={`inline-flex min-h-11 items-center gap-2 text-[0.9375rem] font-medium text-[#8E1238] hover:underline ${FOCUS} focus-visible:outline-[#8E1238]`}
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to the map
        </Link>
      </header>

      <main className={`${COLUMN} flex-1 pt-8 pb-16 sm:pt-14 sm:pb-24`}>
        <h1 className="text-[clamp(2.5rem,8vw,4.25rem)] leading-none font-bold tracking-[-0.025em]">
          Meet the Makers
        </h1>
        <p className="mt-4 max-w-[52ch] text-lg leading-relaxed text-[#5F555A] [text-wrap:pretty]">
          Six students at Amrita&rsquo;s Ettimadai campus built this 3D map.
        </p>

        <ul className="mt-10 divide-y divide-[#E8E2E4] border-t-2 border-[#8E1238] sm:mt-14">
          {MAKERS.map((maker) => (
            <li
              key={maker.slug}
              className="grid gap-x-10 gap-y-3 py-7 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] sm:py-9"
            >
              <div>
                <h2 className="text-[1.75rem] leading-tight font-semibold tracking-[-0.015em]">
                  {maker.name}
                </h2>
                <p className="mt-1.5 text-sm tabular-nums text-[#5F555A]">{maker.rollNumber}</p>
              </div>
              <div className="sm:pt-1">
                <p className="font-semibold text-[#8E1238]">{maker.role}</p>
                <p className="mt-1.5 max-w-[46ch] leading-relaxed text-[#3D3438] [text-wrap:pretty]">
                  {maker.focus}
                </p>
                <a
                  href={maker.githubUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className={`mt-2 inline-flex min-h-9 items-center text-sm text-[#5F555A] decoration-[#CFC5C9] hover:text-[#8E1238] ${LINK} focus-visible:outline-[#8E1238]`}
                >
                  @{maker.githubHandle}
                  <span className="sr-only"> on GitHub (opens in a new tab)</span>
                </a>
              </div>
            </li>
          ))}
        </ul>
      </main>

      {/* The logo file has its own near-black background, so the band matches it */}
      <footer className="bg-[#0D0D0D] text-[#E9E5E7]">
        <div className={`${COLUMN} flex flex-col items-center pt-6 pb-[calc(env(safe-area-inset-bottom)+2rem)] text-center`}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={IDEA_CLUB.logoSrc}
            alt={`${IDEA_CLUB.name}, ${IDEA_CLUB.fullName}`}
            width={1280}
            height={1065}
            className="aspect-[3/2] w-full max-w-md select-none object-cover [mask-composite:intersect] [mask-image:linear-gradient(to_right,transparent,#000_10%,#000_90%,transparent),linear-gradient(to_bottom,transparent,#000_10%,#000_90%,transparent)]"
          />
          <p className="text-lg font-semibold">{IDEA_CLUB.tagline}</p>
          <p className="mt-1 text-sm text-[#B9B1B5]">{IDEA_CLUB.fullName}</p>
          <p className="mt-6 text-sm text-[#B9B1B5]">
            <a
              href={IDEA_CLUB.feedbackUrl}
              target="_blank"
              rel="noopener noreferrer"
              className={`inline-flex min-h-9 items-center text-[#E9E5E7] ${LINK} focus-visible:outline-white`}
            >
              Send feedback<span className="sr-only"> (opens in a new tab)</span>
            </a>
          </p>
          <p className="mt-1 text-xs text-[#9B9397]">Map data from OpenStreetMap contributors.</p>
        </div>
      </footer>
    </div>
  );
}

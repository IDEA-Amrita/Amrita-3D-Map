import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, ArrowUpRight, MapPin } from "lucide-react";
import { IDEA_CLUB, MAKERS } from "@/data/makers";

export const metadata: Metadata = {
  title: "Meet the Makers | Amrita Campus 3D Map",
  description:
    "Meet the six student builders behind the Amrita Vishwa Vidyapeetham Coimbatore 3D Campus Map, built at iDEA.",
};

export default function MakersPage() {
  return (
    <div
      data-scrollable-page=""
      className="min-h-dvh bg-[#F9F6F2] text-[#171216] selection:bg-[#8E1238]/15 selection:text-[#171216]"
    >
      <header className="sticky top-0 z-30 border-b border-[#E6DED5] bg-[#F9F6F2]/92 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-5 sm:px-8">
          <Link
            href="/"
            className="inline-flex min-w-0 items-center gap-2.5 rounded-lg py-1.5 text-[#171216] hover:text-[#8E1238] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#8E1238]"
          >
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#8E1238] text-[#FAF7F5]">
              <MapPin className="h-4 w-4" aria-hidden="true" />
            </span>
            <span className="truncate text-[0.9375rem] font-semibold tracking-tight">
              Amrita Campus 3D Map
            </span>
          </Link>

          <nav aria-label="Primary" className="flex shrink-0 items-center gap-2 sm:gap-3">
            <a
              href={IDEA_CLUB.repoUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="hidden min-h-10 items-center gap-1 rounded-lg border border-[#D8CEC3] bg-[#FFFDFB] px-3.5 text-sm font-medium text-[#171216] hover:border-[#8E1238]/50 hover:text-[#8E1238] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#8E1238] sm:inline-flex"
            >
              GitHub
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="sr-only"> (opens in a new tab)</span>
            </a>
            <Link
              href="/"
              className="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-[#8E1238] px-3.5 text-sm font-semibold text-[#FAF7F5] hover:bg-[#740E2D] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#8E1238] sm:px-4"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Open 3D Map</span>
            </Link>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-5 pt-10 pb-16 sm:px-8 sm:pt-14 sm:pb-24">
        {/* Asymmetric hero pairing team intro with the iDEA club feature */}
        <section
          aria-labelledby="makers-heading"
          className="grid grid-cols-1 items-center gap-8 lg:grid-cols-12 lg:gap-12"
        >
          <div className="lg:col-span-7">
            <p className="text-sm font-semibold tracking-[0.02em] text-[#8E1238]">
              Amrita Vishwa Vidyapeetham, Coimbatore
            </p>
            <h1
              id="makers-heading"
              className="mt-2.5 text-[clamp(2.35rem,5vw,3.5rem)] leading-[1.06] font-bold tracking-[-0.03em] text-[#171216]"
            >
              Meet the Makers
            </h1>
            <p className="mt-4 max-w-[54ch] text-base leading-relaxed text-[#594E54] sm:text-lg [text-wrap:pretty]">
              Six students at the Ettimadai campus built this interactive 3D map from satellite
              imagery, on-site footage, and open geospatial data so anyone can explore campus in
              the browser.
            </p>

            <dl className="mt-7 flex flex-wrap gap-x-8 gap-y-4 border-t border-[#E6DED5] pt-5">
              <div>
                <dt className="text-xs font-medium tracking-[0.04em] text-[#594E54] uppercase">
                  Builders
                </dt>
                <dd className="mt-0.5 text-lg font-semibold tabular-nums text-[#171216]">
                  6 Students
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium tracking-[0.04em] text-[#594E54] uppercase">
                  Campus
                </dt>
                <dd className="mt-0.5 text-lg font-semibold text-[#171216]">
                  Ettimadai
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium tracking-[0.04em] text-[#594E54] uppercase">
                  Club
                </dt>
                <dd className="mt-0.5 text-lg font-semibold text-[#171216]">
                  Open Source at {IDEA_CLUB.name}
                </dd>
              </div>
            </dl>
          </div>

          <aside
            aria-label="Club credit"
            className="overflow-hidden rounded-2xl border border-[#242124] bg-[#0B0B0D] text-[#F5F2EE] lg:col-span-5"
          >
            <div className="relative bg-[#070707]">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={IDEA_CLUB.logoSrc}
                alt="iDEA, Integrated Development Environment of Amrita"
                width={1280}
                height={1065}
                className="block h-auto w-full select-none object-cover"
              />
              <div
                aria-hidden="true"
                className="pointer-events-none absolute inset-x-0 bottom-0 h-14 bg-gradient-to-t from-[#0B0B0D] to-transparent"
              />
            </div>

            <div className="flex items-end justify-between gap-4 border-t border-white/10 px-6 pb-6 pt-5 sm:px-7">
              <div>
                <p className="text-base font-semibold tracking-tight text-[#F5F2EE]">
                  {IDEA_CLUB.tagline}
                </p>
                <p className="mt-1 max-w-[28ch] text-xs leading-relaxed text-[#C7C0C3]">
                  {IDEA_CLUB.fullName}
                </p>
              </div>
              <a
                href={IDEA_CLUB.githubUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-10 shrink-0 items-center gap-1 rounded-lg border border-white/18 bg-white/6 px-3 text-xs font-semibold text-[#F5F2EE] hover:border-white/38 hover:bg-white/12 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
              >
                IDEA-Amrita
                <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                <span className="sr-only"> (opens in a new tab)</span>
              </a>
            </div>
          </aside>
        </section>

        {/* Team grid */}
        <section aria-labelledby="team-heading" className="mt-16 sm:mt-20">
          <div className="mb-8 flex flex-col justify-between gap-2 border-b border-[#E6DED5] pb-4 sm:flex-row sm:items-end">
            <div>
              <h2
                id="team-heading"
                className="text-2xl font-bold tracking-[-0.02em] text-[#171216] sm:text-[1.75rem]"
              >
                The Team
              </h2>
            </div>
            <p className="text-sm text-[#594E54]">
              Student contributors building the 3D scene, routing, and web app.
            </p>
          </div>

          <ul className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {MAKERS.map((maker) => (
              <li
                key={maker.slug}
                className="flex flex-col overflow-hidden rounded-2xl border border-[#E6DED5] bg-[#FFFDFB]"
              >
                <div
                  className="relative aspect-[4/3] w-full overflow-hidden"
                  style={maker.photo ? undefined : { background: maker.monogramBg }}
                >
                  {maker.photo ? (
                    /* eslint-disable-next-line @next/next/no-img-element */
                    <img
                      src={maker.photo}
                      alt={maker.name}
                      className="h-full w-full object-cover object-top"
                    />
                  ) : (
                    <>
                      {/* Subtle architectural drafting crosshairs behind the monogram */}
                      <div
                        aria-hidden="true"
                        className="absolute inset-0"
                        style={{
                          backgroundImage: `linear-gradient(to right, ${maker.monogramAccent} 1px, transparent 1px), linear-gradient(to bottom, ${maker.monogramAccent} 1px, transparent 1px)`,
                          backgroundSize: "48px 48px",
                          backgroundPosition: "center center",
                          maskImage:
                            "radial-gradient(circle at 50% 50%, rgba(0,0,0,0.45) 0%, transparent 72%)",
                          WebkitMaskImage:
                            "radial-gradient(circle at 50% 50%, rgba(0,0,0,0.45) 0%, transparent 72%)",
                        }}
                      />
                      <div className="relative flex h-full w-full items-center justify-center">
                        <span
                          aria-hidden="true"
                          className="select-none text-[3.25rem] font-semibold tracking-[-0.03em] text-[#FAF7F5]"
                        >
                          {maker.initials}
                        </span>
                      </div>
                    </>
                  )}
                </div>

                <div className="flex flex-1 flex-col p-5 sm:p-6">
                  <p className="text-xs font-semibold tracking-[0.06em] text-[#8E1238] uppercase">
                    {maker.role}
                  </p>
                  <h3 className="mt-1.5 text-xl font-semibold tracking-[-0.015em] text-[#171216]">
                    {maker.name}
                  </h3>
                  <p className="mt-2 flex-1 text-sm leading-relaxed text-[#594E54]">
                    {maker.focus}
                  </p>

                  <div className="mt-5 flex items-center justify-between border-t border-[#EEE7DF] pt-4">
                    <a
                      href={maker.githubUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex min-h-9 items-center gap-1 rounded-md text-sm font-medium text-[#171216] hover:text-[#8E1238] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#8E1238]"
                    >
                      <span>@{maker.githubHandle}</span>
                      <ArrowUpRight className="h-3.5 w-3.5 text-[#594E54]" aria-hidden="true" />
                      <span className="sr-only"> on GitHub (opens in a new tab)</span>
                    </a>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </section>
      </main>

      <footer className="border-t border-[#E6DED5] bg-[#F3EEE8]">
        <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-4 px-5 py-8 sm:flex-row sm:items-center sm:px-8">
          <div>
            <p className="text-sm font-semibold text-[#171216]">
              {IDEA_CLUB.tagline}, Amrita Vishwa Vidyapeetham, Coimbatore
            </p>
            <p className="mt-0.5 text-xs text-[#594E54]">
              Ettimadai Campus interactive 3D map. Map data from OpenStreetMap contributors.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm font-medium text-[#171216]">
            <Link
              href="/"
              className="rounded hover:text-[#8E1238] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#8E1238]"
            >
              Open 3D Map
            </Link>
            <a
              href={IDEA_CLUB.repoUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-0.5 rounded hover:text-[#8E1238] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#8E1238]"
            >
              GitHub Repo
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="sr-only"> (opens in a new tab)</span>
            </a>
            <a
              href={IDEA_CLUB.feedbackUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-0.5 rounded hover:text-[#8E1238] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#8E1238]"
            >
              Feedback
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="sr-only"> (opens in a new tab)</span>
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}

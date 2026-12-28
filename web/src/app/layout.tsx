import type { Metadata, Viewport } from "next";
import { Analytics } from "@vercel/analytics/next";
import { Barlow } from "next/font/google";
import { PAGE_TONE } from "@/lib/pageTone";
import "./globals.css";

const barlow = Barlow({
  variable: "--font-barlow",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});

export const metadata: Metadata = {
  title: "Amrita Campus 3D Map",
  description:
    "Interactive 3D campus map for Amrita Vishwa Vidyapeetham, Coimbatore (Ettimadai)",
  appleWebApp: { capable: true, title: "Amrita Map", statusBarStyle: "black-translucent" },
  // iPhones still look for the older name before letting the page draw under the clock
  other: { "apple-mobile-web-app-capable": "yes" },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: PAGE_TONE.loading,
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${barlow.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        {children}
        <Analytics />
      </body>
    </html>
  );
}

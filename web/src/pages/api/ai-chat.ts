import type { NextApiRequest, NextApiResponse } from "next";
import { checkQuerySafety } from "@/lib/safetyGuard";

export const config = { api: { bodyParser: { sizeLimit: "4kb" } } };

// Legacy clients may still request a rewrite. Never forward arbitrary context
// or replace a verified local answer with generated prose.
export default function aiChat(req: NextApiRequest, res: NextApiResponse) {
  res.setHeader("Cache-Control", "no-store");
  if (req.method !== "POST") return res.status(405).end();
  const question = req.body?.question;
  if (typeof question !== "string" || !question.trim()) {
    return res.status(400).json({ error: "Missing question" });
  }
  const refusal = checkQuerySafety(question);
  if (refusal) return res.status(200).json({ reply: refusal.reply });
  return res.status(410).end();
}

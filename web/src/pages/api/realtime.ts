import type { NextApiRequest, NextApiResponse } from "next";

export const config = { api: { bodyParser: { sizeLimit: "1kb" } } };

// A direct model session would bypass transcript validation and local action checks.
export default function realtime(req: NextApiRequest, res: NextApiResponse) {
  res.setHeader("Cache-Control", "no-store");
  return res.status(req.method === "POST" ? 410 : 405).end();
}

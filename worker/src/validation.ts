import { z } from "zod";
import { HTTPException } from "hono/http-exception";
import type { Context } from "hono";
import { artifacts, type Env } from "./types";
export const idSchema = z.string().regex(/^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$/);
const date = z.iso.date();
const repoPath = z
  .string()
  .max(300)
  .refine(
    (p) =>
      !p.startsWith("/") &&
      p.split("/").every((x) => x && x !== "." && x !== "..") &&
      !/[\\\x00-\x1f]/.test(p),
  );
export function isAllowedStrategyPath(p: string): boolean {
  if (!p.endsWith(".py")) return false;
  const segs = p.split("/");
  const file = segs[segs.length - 1] ?? "";
  if (!file || file.startsWith("_") || /^test_/i.test(file)) return false;
  if (segs.some((s) => s.startsWith("_") || s.startsWith("."))) return false;
  return (
    /^track1_live\/strategy\/[^/]+\.py$/.test(p) ||
    /^track2_research\/(?:[^/]+\/)*[^/]+\.py$/.test(p)
  );
}
export const specSchema = z
  .object({
    job_id: idSchema,
    author: z.string().trim().min(1).max(100),
    strategy: repoPath.refine(isAllowedStrategyPath),
    start_date: date,
    end_date: date,
    initial_cash: z.number().positive().max(1e12),
    benchmark: z.string().max(64).optional(),
    price_mode: z.enum(["open", "mid", "10:30", "px_1030"]).default("open"),
    params_override: z.record(z.string(), z.unknown()).default({}),
    reconcile_against: repoPath.nullable().optional(),
    notes: z.string().max(10000).default(""),
    cancel_requested: z.boolean().optional(),
    created_at: z.string().max(64).optional(),
  })
  .refine(
    (s) => s.start_date <= s.end_date,
    "start_date must not exceed end_date",
  );
export function fail(
  status: 400 | 401 | 404 | 409 | 413 | 502 | 503,
  code: string,
  message: string,
): never {
  throw new HTTPException(status, {
    res: Response.json({ error: { code, message } }, { status }),
  });
}
export async function body<T extends z.ZodType>(
  c: Context<Env>,
  schema: T,
): Promise<z.infer<T>> {
  let value: unknown;
  try {
    value = await c.req.json();
  } catch {
    return fail(400, "INVALID_JSON", "Invalid JSON request");
  }
  const result = schema.safeParse(value);
  if (!result.success)
    return fail(
      400,
      "INVALID_REQUEST",
      result.error.issues
        .map((x) => `${x.path.join(".")}: ${x.message}`)
        .join("; "),
    );
  return result.data;
}
export function id(value: string) {
  if (!idSchema.safeParse(value).success)
    fail(400, "INVALID_ID", "Invalid identifier");
  return value;
}
export function artifactName(name: string): keyof typeof artifacts {
  if (!Object.hasOwn(artifacts, name))
    fail(400, "INVALID_ARTIFACT", "Artifact filename is not allowed");
  return name as keyof typeof artifacts;
}

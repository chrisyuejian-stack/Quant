import type { Bindings } from "../types";
import type { JobSpec } from "../../../docs/web_gui/protocol_types";
import { fail } from "../validation";
export interface TreeEntry {
  path: string;
  sha: string;
  type: string;
}
export class GitHub {
  repo: string;
  constructor(private env: Bindings) {
    this.repo = env.GITHUB_REPO || "chrisyuejian-stack/Quant";
  }
  async request(
    path: string,
    init?: RequestInit,
    allowMissing = false,
  ): Promise<any> {
    if (!this.env.GITHUB_TOKEN)
      fail(
        503,
        "GITHUB_NOT_CONFIGURED",
        "GitHub credentials are not configured",
      );
    let response: Response;
    try {
      response = await fetch(
        `https://api.github.com/repos/${this.repo}${path}`,
        {
          ...init,
          headers: {
            Authorization: `Bearer ${this.env.GITHUB_TOKEN}`,
            Accept: "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "quant-worker",
            "Content-Type": "application/json",
          },
          signal: AbortSignal.timeout(15000),
        },
      );
    } catch {
      return fail(502, "GITHUB_UNAVAILABLE", "GitHub request failed");
    }
    if (allowMissing && response.status === 404) return null;
    if (!response.ok) {
      if (init?.method === "PUT" && [409, 422].includes(response.status))
        fail(409, "JOB_EXISTS", "Job already exists or conflicts on GitHub");
      fail(502, "GITHUB_ERROR", `GitHub returned HTTP ${response.status}`);
    }
    return response.json();
  }
  async createJob(spec: JobSpec) {
    const text = JSON.stringify(spec, null, 2) + "\n";
    const content = btoa(
      Array.from(new TextEncoder().encode(text), (b) =>
        String.fromCharCode(b),
      ).join(""),
    );
    const result = await this.request(
      `/contents/jobs/${encodeURIComponent(spec.job_id)}/spec.json`,
      {
        method: "PUT",
        body: JSON.stringify({
          message: `[tools] GUI创建任务 ${spec.job_id}`,
          branch: "main",
          content,
        }),
      },
    );
    return result.commit.sha as string;
  }
  async tree(branch: string, optional = false): Promise<TreeEntry[]> {
    const result = await this.request(
      `/git/trees/${encodeURIComponent(branch)}?recursive=1`,
      undefined,
      optional,
    );
    if (!result) return [];
    if (result.truncated)
      fail(
        502,
        "GITHUB_TREE_TRUNCATED",
        "GitHub tree is truncated; refusing incomplete sync",
      );
    return result.tree;
  }
  async blob(entry: TreeEntry) {
    const value = await this.request(`/git/blobs/${entry.sha}`);
    if (value.encoding !== "base64")
      fail(502, "GITHUB_ENCODING", "Unsupported GitHub blob encoding");
    const text = new TextDecoder().decode(
      Uint8Array.from(atob(value.content.replace(/\s/g, "")), (c) =>
        c.charCodeAt(0),
      ),
    );
    try {
      return JSON.parse(text);
    } catch {
      return fail(502, "INVALID_GITHUB_JSON", `Invalid JSON in ${entry.path}`);
    }
  }
}
let strategyCache: { repo: string; expires: number; value: any } | undefined;
export function clearStrategyCache() {
  strategyCache = undefined;
}
export async function strategies(env: Bindings) {
  const github = new GitHub(env);
  if (strategyCache?.repo === github.repo && strategyCache.expires > Date.now())
    return strategyCache.value;
  const entries = await github.tree("main");
  const items = entries
    .filter(
      (e) =>
        e.type === "blob" &&
        (/^track1_live\/strategy\/[^/]+\.py$/.test(e.path) ||
          /^track2_research\/(?:[^/]+\/)*strategy[^/]*\.py$/.test(e.path)),
    )
    .map((e) => ({
      path: e.path,
      label: e.path.split("/").pop()!.replace(/\.py$/, ""),
      version: e.path.match(/v\d+(?:\.\d+)*/)?.[0],
    }))
    .sort((a, b) => a.path.localeCompare(b.path));
  const baseline = items.find(
    (e) => e.path === "track1_live/strategy/adaptive_satellite_v2.19.py",
  );
  const presets = baseline
    ? [
        {
          id: "v219_full",
          name: "V2.19 全样本对账",
          description: "历史基线复现；不代表已通过对账",
          spec: {
            strategy: baseline.path,
            start_date: "2023-01-03",
            end_date: "2026-08-14",
            initial_cash: 100000,
            benchmark: "000852.XSHG",
            price_mode: "open",
            params_override: {},
            reconcile_against: "track1_live/backtests/v2.19",
          },
        },
      ]
    : [];
  const value = { strategies: items, presets };
  strategyCache = { repo: github.repo, expires: Date.now() + 60000, value };
  return value;
}

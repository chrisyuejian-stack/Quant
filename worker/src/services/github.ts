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
  async createJobsBatch(specs: JobSpec[], commitMessage: string): Promise<string> {
    if (!specs.length) fail(400, "EMPTY_BATCH", "No jobs to create");
    const ref = await this.request("/git/ref/heads/main");
    const baseCommitSha = ref?.object?.sha;
    if (typeof baseCommitSha !== "string")
      fail(502, "GITHUB_ERROR", "Unable to resolve main branch HEAD");
    const baseCommit = await this.request(`/git/commits/${baseCommitSha}`);
    const baseTreeSha = baseCommit?.tree?.sha;
    if (typeof baseTreeSha !== "string")
      fail(502, "GITHUB_ERROR", "Unable to resolve main tree SHA");
    const treeEntries = specs.map((spec) => ({
      path: `jobs/${spec.job_id}/spec.json`,
      mode: "100644",
      type: "blob",
      content: JSON.stringify(spec, null, 2) + "\n",
    }));
    const newTree = await this.request("/git/trees", {
      method: "POST",
      body: JSON.stringify({ base_tree: baseTreeSha, tree: treeEntries }),
    });
    const newCommit = await this.request("/git/commits", {
      method: "POST",
      body: JSON.stringify({
        message: commitMessage,
        tree: newTree.sha,
        parents: [baseCommitSha],
      }),
    });
    await this.request("/git/refs/heads/main", {
      method: "PATCH",
      body: JSON.stringify({ sha: newCommit.sha, force: false }),
    });
    return newCommit.sha as string;
  }
  async markJobCancelled(jobId: string): Promise<boolean> {
    if (!this.env.GITHUB_TOKEN) return false;
    try {
      const path = `/contents/jobs/${encodeURIComponent(jobId)}/spec.json`;
      const current = await this.request(`${path}?ref=main`, undefined, true);
      if (
        !current ||
        typeof current.sha !== "string" ||
        current.encoding !== "base64"
      )
        return false;
      const rawText = new TextDecoder().decode(
        Uint8Array.from(
          atob(String(current.content).replace(/\s/g, "")),
          (ch) => ch.charCodeAt(0),
        ),
      );
      const specObj = JSON.parse(rawText);
      if (!specObj || typeof specObj !== "object" || Array.isArray(specObj))
        return false;
      if (specObj.cancel_requested === true) return true;
      specObj.cancel_requested = true;
      const nextText = JSON.stringify(specObj, null, 2) + "\n";
      const content = btoa(
        Array.from(new TextEncoder().encode(nextText), (b) =>
          String.fromCharCode(b),
        ).join(""),
      );
      await this.request(path, {
        method: "PUT",
        body: JSON.stringify({
          message: `[tools] GUI取消任务 ${jobId}`,
          branch: "main",
          sha: current.sha,
          content,
        }),
      });
      return true;
    } catch {
      return false;
    }
  }
  async requestWithEtag(
    path: string,
    etag: string | null = null,
    allowMissing = false,
  ): Promise<{ notModified: true; etag: string | null } | { notModified: false; data: any; etag: string | null }> {
    if (!this.env.GITHUB_TOKEN)
      fail(
        503,
        "GITHUB_NOT_CONFIGURED",
        "GitHub credentials are not configured",
      );
    const headers: Record<string, string> = {
      Authorization: `Bearer ${this.env.GITHUB_TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "quant-worker",
      "Content-Type": "application/json",
    };
    if (etag) headers["If-None-Match"] = etag;
    let response: Response;
    try {
      response = await fetch(
        `https://api.github.com/repos/${this.repo}${path}`,
        { headers, signal: AbortSignal.timeout(15000) },
      );
    } catch {
      return fail(502, "GITHUB_UNAVAILABLE", "GitHub request failed");
    }
    const nextEtag = response.headers.get("etag") ?? etag;
    if (response.status === 304) return { notModified: true, etag: nextEtag };
    if (allowMissing && response.status === 404)
      return { notModified: false, data: null, etag: nextEtag };
    if (!response.ok)
      fail(502, "GITHUB_ERROR", `GitHub returned HTTP ${response.status}`);
    return { notModified: false, data: await response.json(), etag: nextEtag };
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
  async treeWithEtag(
    branch: string,
    etag: string | null = null,
    optional = false,
  ): Promise<{ notModified: true; etag: string | null } | { notModified: false; entries: TreeEntry[]; etag: string | null }> {
    const res = await this.requestWithEtag(
      `/git/trees/${encodeURIComponent(branch)}?recursive=1`,
      etag,
      optional,
    );
    if (res.notModified) return res;
    if (!res.data) return { notModified: false, entries: [], etag: res.etag };
    if (res.data.truncated)
      fail(
        502,
        "GITHUB_TREE_TRUNCATED",
        "GitHub tree is truncated; refusing incomplete sync",
      );
    return {
      notModified: false,
      entries: Array.isArray(res.data.tree) ? res.data.tree : [],
      etag: res.etag,
    };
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
function inferTrackMeta(path: string): {
  track: "track1" | "track2";
  idea_group: string;
} {
  if (path.startsWith("track2_research/")) {
    const rest = path.slice("track2_research/".length).split("/");
    if (rest[0] === "ideas" && rest.length >= 3) {
      return { track: "track2", idea_group: rest[1]! };
    }
    return {
      track: "track2",
      idea_group: rest.length >= 2 ? rest[0]! : "general",
    };
  }
  return { track: "track1", idea_group: "live" };
}
const V219_PARAMS = [
  {
    key: "rebalance_days",
    label: "调仓周期 (rebalance_days)",
    type: "int",
    default: 5,
    placeholder: "默认 5",
  },
  {
    key: "growth_min_score",
    label: "成长门槛 (growth_min_score)",
    type: "float",
    default: 0.0,
    placeholder: "默认 0.0",
  },
  {
    key: "conbond_fixed_weight",
    label: "转债固定权重 (conbond_fixed_weight)",
    type: "float",
    default: 0.15,
    placeholder: "默认 0.15 (如 0.10)",
  },
  {
    key: "position_defend_periods",
    label: "防守确认期数 (position_defend_periods)",
    type: "int",
    default: 3,
    placeholder: "默认 3",
  },
];
function buildGenericPresets(strategyPath: string, benchmark = "000300.XSHG") {
  return [
    {
      id: `${strategyPath}::full`,
      name: "全样本回测区间",
      description: "2023-01-03 ~ 2026-08-14 · 完整牛熊跨周期检验",
      spec: {
        strategy: strategyPath,
        start_date: "2023-01-03",
        end_date: "2026-08-14",
        initial_cash: 100000,
        benchmark,
        price_mode: "open",
        params_override: {},
        reconcile_against: null,
      },
    },
    {
      id: `${strategyPath}::bear`,
      name: "下跌防守压力测试",
      description: "2023-01-03 ~ 2024-09-12 · 检验最大回撤与水下恢复期",
      spec: {
        strategy: strategyPath,
        start_date: "2023-01-03",
        end_date: "2024-09-12",
        initial_cash: 100000,
        benchmark,
        price_mode: "open",
        params_override: {},
        reconcile_against: null,
      },
    },
    {
      id: `${strategyPath}::recent`,
      name: "2026 近期样本段",
      description: "2026-01-05 ~ 2026-08-14 · 快速核对近期配置权重与信号",
      spec: {
        strategy: strategyPath,
        start_date: "2026-01-05",
        end_date: "2026-08-14",
        initial_cash: 100000,
        benchmark,
        price_mode: "open",
        params_override: {},
        reconcile_against: null,
      },
    },
  ];
}
export async function strategies(env: Bindings) {
  const github = new GitHub(env);
  if (strategyCache?.repo === github.repo && strategyCache.expires > Date.now())
    return strategyCache.value;
  // Also check D1 persistent cache (10-minute TTL) so cold Worker isolates do not re-fetch all .meta.json blobs
  try {
    const cached = await env.DB.prepare(
      "SELECT value, updated_at FROM sync_meta WHERE key=?",
    )
      .bind(`strategies_cache:${github.repo}`)
      .first<{ value: string; updated_at: string }>();
    if (
      cached &&
      Number.isFinite(Date.parse(cached.updated_at)) &&
      Date.now() - Date.parse(cached.updated_at) < 10 * 60 * 1000
    ) {
      const parsed = JSON.parse(cached.value);
      strategyCache = {
        repo: github.repo,
        expires: Date.now() + 10 * 60 * 1000,
        value: parsed,
      };
      return parsed;
    }
  } catch {
    // Ignore if sync_meta table unavailable in older mock setups
  }
  const entries = await github.tree("main");
  const entryByPath = new Map(
    entries.filter((e) => e.type === "blob").map((e) => [e.path, e]),
  );
  const pyEntries = entries
    .filter((e) => {
      if (e.type !== "blob" || !e.path.endsWith(".py")) return false;
      const segs = e.path.split("/");
      const file = segs[segs.length - 1] ?? "";
      if (!file || file.startsWith("_") || /^test_/i.test(file)) return false;
      if (segs.some((s) => s.startsWith("_") || s.startsWith(".")))
        return false;
      return (
        /^track1_live\/strategy\/[^/]+\.py$/.test(e.path) ||
        /^track2_research\/(?:[^/]+\/)*[^/]+\.py$/.test(e.path)
      );
    })
    .sort((a, b) => a.path.localeCompare(b.path));

  const baselinePresetsForPath = (path: string) => [
    {
      id: "v219_full",
      name: "V2.19 全样本对账",
      description: "2023-01-03 ~ 2026-08-14 · 开启聚宽官方逐笔对账",
      spec: {
        strategy: path,
        start_date: "2023-01-03",
        end_date: "2026-08-14",
        initial_cash: 100000,
        benchmark: "000852.XSHG",
        price_mode: "open",
        params_override: {},
        reconcile_against: "track1_live/backtests/v2.19",
      },
    },
    {
      id: "bear_stress",
      name: "熊市下跌压力测试",
      description: "2023-01-03 ~ 2024-09-12 · 检验防守与最大回撤",
      spec: {
        strategy: path,
        start_date: "2023-01-03",
        end_date: "2024-09-12",
        initial_cash: 100000,
        benchmark: "000852.XSHG",
        price_mode: "open",
        params_override: {},
        reconcile_against: null,
      },
    },
    {
      id: "sim_period",
      name: "2026 模拟盘同期区间",
      description: "2026-01-05 ~ 2026-08-14 · 高频排查近期信号",
      spec: {
        strategy: path,
        start_date: "2026-01-05",
        end_date: "2026-08-14",
        initial_cash: 100000,
        benchmark: "000852.XSHG",
        price_mode: "open",
        params_override: {},
        reconcile_against: null,
      },
    },
  ];

  const items = await Promise.all(
    pyEntries.map(async (e) => {
      const { track, idea_group } = inferTrackMeta(e.path);
      const stem = e.path.replace(/\.py$/, "");
      const dir = e.path.split("/").slice(0, -1).join("/");
      const sidecar =
        entryByPath.get(`${stem}.meta.json`) ??
        entryByPath.get(`${dir}/quant_meta.json`);
      let meta: Record<string, any> | null = null;
      if (sidecar) {
        try {
          const parsed = await github.blob(sidecar);
          if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
            meta = parsed;
          }
        } catch {
          meta = null;
        }
      }
      const isV219 =
        e.path === "track1_live/strategy/adaptive_satellite_v2.19.py";
      const isAdaptiveSat = /adaptive_satellite_v\d/i.test(e.path);
      const defaultBm =
        (typeof meta?.benchmark === "string" && meta.benchmark) ||
        (isAdaptiveSat ? "000852.XSHG" : "000300.XSHG");
      const rawPresets = Array.isArray(meta?.presets)
        ? meta!.presets.map((p: any, idx: number) => ({
            id: String(p.id || `${e.path}::p${idx}`),
            name: String(p.name || `预设 ${idx + 1}`),
            description: String(p.description || ""),
            spec: {
              strategy: e.path,
              start_date: String(p.start_date || p.spec?.start_date || "2023-01-03"),
              end_date: String(p.end_date || p.spec?.end_date || "2026-08-14"),
              initial_cash: Number(p.initial_cash || p.spec?.initial_cash || 100000),
              benchmark: String(p.benchmark || p.spec?.benchmark || defaultBm),
              price_mode: String(p.price_mode || p.spec?.price_mode || "open"),
              params_override:
                p.params_override || p.spec?.params_override || {},
              reconcile_against:
                p.reconcile_against ?? p.spec?.reconcile_against ?? null,
            },
          }))
        : isV219
          ? baselinePresetsForPath(e.path)
          : buildGenericPresets(e.path, defaultBm);

      return {
        path: e.path,
        label:
          (typeof meta?.name === "string" && meta.name) ||
          e.path.split("/").pop()!.replace(/\.py$/, ""),
        version: e.path.match(/v\d+(?:\.\d+)*/)?.[0],
        track:
          meta?.track === "track1" || meta?.track === "track2"
            ? meta.track
            : track,
        idea_group:
          (typeof meta?.idea_group === "string" && meta.idea_group) ||
          idea_group,
        category:
          (typeof meta?.category === "string" && meta.category) ||
          (isAdaptiveSat
            ? "动态核心卫星配置"
            : track === "track2"
              ? "新想法研究"
              : "实盘主线"),
        description:
          typeof meta?.description === "string" ? meta.description : undefined,
        benchmark: defaultBm,
        price_mode:
          typeof meta?.price_mode === "string" ? meta.price_mode : "open",
        reconcile_against:
          meta?.reconcile_against !== undefined
            ? meta.reconcile_against
            : isV219
              ? "track1_live/backtests/v2.19"
              : null,
        params: Array.isArray(meta?.params)
          ? meta!.params
          : isAdaptiveSat
            ? V219_PARAMS
            : [],
        presets: rawPresets,
      };
    }),
  );

  const baseline = items.find(
    (e) => e.path === "track1_live/strategy/adaptive_satellite_v2.19.py",
  );
  const presets = baseline ? baselinePresetsForPath(baseline.path) : [];
  const value = { strategies: items, presets };
  strategyCache = {
    repo: github.repo,
    expires: Date.now() + 10 * 60 * 1000,
    value,
  };
  try {
    await env.DB.prepare(
      "INSERT INTO sync_meta (key, value, updated_at) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
    )
      .bind(
        `strategies_cache:${github.repo}`,
        JSON.stringify(value),
        new Date().toISOString(),
      )
      .run();
  } catch {
    // Ignore if sync_meta table unavailable
  }
  return value;
}

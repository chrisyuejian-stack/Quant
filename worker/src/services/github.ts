import type { Env } from '../env';
import { utf8ToBase64 } from '../util';

export class GitHubError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = 'GitHubError';
  }
}

export class GitHubConflictError extends GitHubError {
  constructor(message = 'GitHub 上已存在同名任务文件') {
    super(409, message);
    this.name = 'GitHubConflictError';
  }
}

/** 文件已写入，但响应里没有 commit sha。调用方应回滚。 */
export class GitHubIncompleteError extends GitHubError {
  constructor(public blobSha: string | null) {
    super(502, 'GitHub 响应缺少 commit sha');
    this.name = 'GitHubIncompleteError';
  }
}

export interface GitTreeEntry {
  path: string;
  type: string;
  sha: string;
}

export interface CreatedFile {
  commitSha: string;
  blobSha: string;
}

const API = 'https://api.github.com';

function encodePath(path: string): string {
  return path.split('/').map((part) => encodeURIComponent(part)).join('/');
}

export class GitHubClient {
  constructor(
    private readonly token: string,
    private readonly owner: string,
    private readonly repo: string,
    private readonly apiBase = API,
  ) {}

  static fromEnv(env: Env): GitHubClient {
    const token = env.GITHUB_TOKEN ?? '';
    if (!token) throw new GitHubError(503, '未配置 GITHUB_TOKEN');
    const owner = env.GITHUB_OWNER || 'chrisyuejian-stack';
    const repo = env.GITHUB_REPO || 'Quant';
    if (!/^[A-Za-z0-9_.-]+$/.test(owner) || !/^[A-Za-z0-9_.-]+$/.test(repo)) {
      throw new GitHubError(500, 'GITHUB_OWNER / GITHUB_REPO 不合法');
    }
    return new GitHubClient(token, owner, repo);
  }

  private async request(path: string, init: RequestInit = {}): Promise<Response> {
    const headers = new Headers(init.headers);
    if (!headers.has('Accept')) headers.set('Accept', 'application/vnd.github+json');
    headers.set('User-Agent', 'quant-worker');
    headers.set('X-GitHub-Api-Version', '2022-11-28');
    headers.set('Authorization', `Bearer ${this.token}`);
    return fetch(`${this.apiBase}${path}`, { ...init, headers });
  }

  /** 只创建，不覆盖。文件已存在时 GitHub 返回 422/409，这里转成冲突。 */
  async createFile(path: string, content: string, message: string, branch = 'main'): Promise<CreatedFile> {
    const res = await this.request(`/repos/${this.owner}/${this.repo}/contents/${encodePath(path)}`, {
      method: 'PUT',
      body: JSON.stringify({
        message,
        content: utf8ToBase64(content),
        branch,
      }),
    });
    if (res.status === 409 || res.status === 422) {
      throw new GitHubConflictError();
    }
    const text = await res.text();
    if (!res.ok) {
      throw new GitHubError(res.status, `GitHub 写入失败 (${res.status}): ${text.slice(0, 300)}`);
    }
    let data: { content?: { sha?: string }; commit?: { sha?: string } };
    try {
      data = JSON.parse(text) as { content?: { sha?: string }; commit?: { sha?: string } };
    } catch {
      throw new GitHubIncompleteError(null);
    }
    const commitSha = data.commit?.sha ?? null;
    const blobSha = data.content?.sha ?? null;
    if (!commitSha || !blobSha) throw new GitHubIncompleteError(blobSha);
    return { commitSha, blobSha };
  }

  async deleteFile(path: string, sha: string, message: string, branch = 'main'): Promise<void> {
    const res = await this.request(`/repos/${this.owner}/${this.repo}/contents/${encodePath(path)}`, {
      method: 'DELETE',
      body: JSON.stringify({ message, sha, branch }),
    });
    if (res.status === 404) return;
    if (!res.ok) {
      const text = await res.text();
      throw new GitHubError(res.status, `GitHub 回滚失败 (${res.status}): ${text.slice(0, 300)}`);
    }
  }

  async getBranchSha(branch: string): Promise<string | null> {
    const res = await this.request(`/repos/${this.owner}/${this.repo}/git/ref/heads/${encodeURIComponent(branch)}`);
    if (res.status === 404) return null;
    if (!res.ok) {
      const text = await res.text();
      throw new GitHubError(res.status, text.slice(0, 300));
    }
    const data = await res.json() as { object?: { sha?: string } };
    return data.object?.sha ?? null;
  }

  async getTree(ref: string): Promise<{ entries: GitTreeEntry[]; truncated: boolean } | null> {
    const res = await this.request(
      `/repos/${this.owner}/${this.repo}/git/trees/${encodeURIComponent(ref)}?recursive=1`,
    );
    if (res.status === 404) return null;
    if (!res.ok) {
      const text = await res.text();
      throw new GitHubError(res.status, `读取 ${ref} 失败 (${res.status}): ${text.slice(0, 200)}`);
    }
    const data = await res.json() as {
      tree?: { path?: string; type?: string; sha?: string }[];
      truncated?: boolean;
    };
    const entries: GitTreeEntry[] = [];
    for (const item of data.tree ?? []) {
      if (item.type === 'blob' && item.path && item.sha) {
        entries.push({ path: item.path, type: item.type, sha: item.sha });
      }
    }
    return { entries, truncated: Boolean(data.truncated) };
  }

  async getBlobText(sha: string): Promise<string> {
    const res = await this.request(`/repos/${this.owner}/${this.repo}/git/blobs/${sha}`, {
      headers: { Accept: 'application/vnd.github.raw' },
    });
    if (!res.ok) {
      const text = await res.text();
      throw new GitHubError(res.status, text.slice(0, 300));
    }
    return res.text();
  }
}

import { env } from "cloudflare:workers";
import { describe, expect, it, vi } from "vitest";
import { app } from "../src/index";
import type { Bindings } from "../src/types";

function makeEnv(overrides: Partial<Bindings> = {}): Bindings {
  return {
    ...(env as unknown as Bindings),
    DEEPSEEK_API_KEY: "ds-test-key-123",
    COPILOT_PASSPHRASE: "my-secret-pass",
    COPILOT_DEFAULT_MODEL: "deepseek-v4-pro",
    COPILOT_DAILY_MAX_REQUESTS: "80",
    COPILOT_DAILY_MAX_TOKENS: "1200000",
    ...overrides,
  };
}

function sseResponse(chunks: string[]): Response {
  const enc = new TextEncoder();
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const c of chunks) controller.enqueue(enc.encode(c));
      controller.close();
    },
  });
  return new Response(stream, {
    status: 200,
    headers: { "Content-Type": "text/event-stream; charset=utf-8" },
  });
}

async function loginCookie(testEnv: Bindings): Promise<string> {
  const res = await app.request(
    "https://quant.chrisyuejian.app/api/copilot/auth",
    {
      method: "POST",
      headers: {
        Origin: "https://quant.chrisyuejian.app",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ passphrase: "my-secret-pass" }),
    },
    testEnv,
  );
  expect(res.status).toBe(200);
  const setCookie = res.headers.get("Set-Cookie") || "";
  expect(setCookie).toContain("quant_copilot_session=");
  expect(setCookie).toContain("HttpOnly");
  return setCookie.split(";")[0];
}

describe("DeepSeek Copilot Phase 1 API", () => {
  it("fails closed (503) when neither ACCESS_ENFORCE nor COPILOT_PASSPHRASE is configured", async () => {
    const bareEnv = makeEnv({ COPILOT_PASSPHRASE: "", ACCESS_ENFORCE: "0" });
    const statusRes = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/status",
      { method: "GET" },
      bareEnv,
    );
    expect(statusRes.status).toBe(200);
    const statusJson = (await statusRes.json()) as any;
    expect(statusJson.authenticated).toBe(false);
    expect(statusJson.auth_mode).toBe("unconfigured");
    expect(statusJson.default_model).toBe("deepseek-v4-pro");

    const chatRes = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/chat",
      {
        method: "POST",
        headers: {
          Origin: "https://quant.chrisyuejian.app",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ message: "hello" }),
      },
      bareEnv,
    );
    expect(chatRes.status).toBe(503);
  });

  it("blocks cross-origin POST and enforces brute-force lockout after 5 wrong passphrases", async () => {
    const testEnv = makeEnv();
    const badOrigin = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/auth",
      {
        method: "POST",
        headers: {
          Origin: "https://evil.example.com",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ passphrase: "my-secret-pass" }),
      },
      testEnv,
    );
    expect(badOrigin.status).toBe(401);

    for (let i = 0; i < 5; i++) {
      const r = await app.request(
        "https://quant.chrisyuejian.app/api/copilot/auth",
        {
          method: "POST",
          headers: {
            Origin: "https://quant.chrisyuejian.app",
            "CF-Connecting-IP": "1.2.3.4",
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ passphrase: "wrong" }),
        },
        testEnv,
      );
      expect(r.status).toBe(401);
    }

    const locked = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/auth",
      {
        method: "POST",
        headers: {
          Origin: "https://quant.chrisyuejian.app",
          "CF-Connecting-IP": "1.2.3.4",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ passphrase: "my-secret-pass" }),
      },
      testEnv,
    );
    expect(locked.status).toBe(429);
  });

  it("runs multi-round deepseek-v4-pro thinking+tools SSE loop, preserves reasoning_content, calls DeepSeek Search, proposes Mac mini task, and blocks 2026 vault", async () => {
    const testEnv = makeEnv();
    const cookie = await loginCookie(testEnv);

    // Seed a 2026 sealed job to verify hard isolation
    await testEnv.DB.prepare(
      `INSERT INTO jobs (job_id, source, author, strategy, start_date, end_date, initial_cash, status, created_at, updated_at)
       VALUES ('2026_rf_vault_secret', 'github', 'AI', 'track2_research/demo.py', '2026-01-01', '2026-12-01', 100000, 'done', '2026-12-01T00:00:00Z', '2026-12-01T00:00:00Z')`,
    ).run();

    const capturedBodies: any[] = [];
    let chatTurn = 0;

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
      if (url.endsWith("/chat/completions")) {
        const reqBody = JSON.parse(String(init?.body || "{}"));
        capturedBodies.push(reqBody);
        chatTurn += 1;
        if (chatTurn === 1) {
          // Turn 1: thinking + 3 tool calls (web_search, get_backtest_detail on vault, propose_backtest_task)
          return sseResponse([
            `data: ${JSON.stringify({ choices: [{ delta: { reasoning_content: "先联网查询并检查任务提案" } }] })}\n\n`,
            `data: ${JSON.stringify({
              choices: [
                {
                  delta: {
                    tool_calls: [
                      {
                        index: 0,
                        id: "tc_search",
                        type: "function",
                        function: { name: "web_search", arguments: '{"query":"黄金ETF最新宏观"}' },
                      },
                      {
                        index: 1,
                        id: "tc_vault",
                        type: "function",
                        function: { name: "get_backtest_detail", arguments: '{"job_id":"2026_rf_vault_secret"}' },
                      },
                      {
                        index: 2,
                        id: "tc_prop",
                        type: "function",
                        function: {
                          name: "propose_backtest_task",
                          arguments: JSON.stringify({
                            kind: "sweep",
                            title: "黄金阈值扫描",
                            strategy: "track2_research/demo/gold_trend_v1.py",
                            start_date: "2020-01-01",
                            end_date: "2025-12-31",
                            axis_x: { key: "stop_loss", values: [0.06, 0.08, 0.1] },
                          }),
                        },
                      },
                    ],
                  },
                },
              ],
            })}\n\n`,
            `data: ${JSON.stringify({
              choices: [{ delta: {}, finish_reason: "tool_calls" }],
              usage: { prompt_tokens: 1200, completion_tokens: 80, prompt_cache_hit_tokens: 800 },
            })}\n\n`,
            "data: [DONE]\n\n",
          ]);
        }
        // Turn 2: final answer
        return sseResponse([
          `data: ${JSON.stringify({ choices: [{ delta: { reasoning_content: "已拿到全部证据，整理回复" } }] })}\n\n`,
          `data: ${JSON.stringify({ choices: [{ delta: { content: "已完成分析：联网命中黄金动态 [E1]，已拦截封存箱 [E2]，并生成 3 组扫描提案 [E3]。" } }] })}\n\n`,
          `data: ${JSON.stringify({
            choices: [{ delta: {}, finish_reason: "stop" }],
            usage: { prompt_tokens: 1800, completion_tokens: 120, prompt_cache_hit_tokens: 1200 },
          })}\n\n`,
          "data: [DONE]\n\n",
        ]);
      }

      if (url.endsWith("/v1/tools/search")) {
        return Response.json({
          results: [
            {
              rerank_score: 2.3,
              title: "黄金ETF资金流向简报",
              url: "https://example.com/gold",
              snippet: "资金流入稳健",
              summary: "黄金ETF近一周呈现净流入态势。",
              site_name: "财经网",
              site_icon: null,
              date: "2026-12-14T02:00:00Z",
              authority: 3,
            },
          ],
        });
      }

      throw new Error(`Unexpected fetch URL: ${url}`);
    });

    const res = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/chat",
      {
        method: "POST",
        headers: {
          Origin: "https://quant.chrisyuejian.app",
          Cookie: cookie,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          message: "联网查黄金ETF并帮我提案扫描参数",
          web_search: true,
          thinking: true,
        }),
      },
      testEnv,
    );

    expect(res.status).toBe(200);
    const sseText = await res.text();
    expect(fetchSpy).toHaveBeenCalled();

    // Verify default model is deepseek-v4-pro & thinking enabled
    expect(capturedBodies.length).toBe(2);
    expect(capturedBodies[0].model).toBe("deepseek-v4-pro");
    expect(capturedBodies[0].thinking).toEqual({ type: "enabled" });

    // CRITICAL: Verify Turn 2 passes back reasoning_content on the assistant message
    const turn2Assistant = capturedBodies[1].messages.find((m: any) => m.role === "assistant");
    expect(turn2Assistant.reasoning_content).toBe("先联网查询并检查任务提案");

    // Verify SSE events emitted
    expect(sseText).toContain("event: meta");
    expect(sseText).toContain("event: evidence");
    expect(sseText).toContain("黄金ETF资金流向简报");
    expect(sseText).toContain("封存箱拦截");
    expect(sseText).toContain("event: action_proposal");
    expect(sseText).toContain("黄金阈值扫描");
    expect(sseText).toContain("event: verify");
    expect(sseText).toContain("event: usage");
    expect(sseText).toContain("event: done");

    // Verify D1 usage ledger recorded tokens & web search
    const statusRes = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/status",
      { method: "GET", headers: { Cookie: cookie } },
      testEnv,
    );
    const statusJson = (await statusRes.json()) as any;
    expect(statusJson.authenticated).toBe(true);
    expect(statusJson.quota.req_count).toBe(1);
    expect(statusJson.quota.web_search_count).toBe(1);
    expect(statusJson.quota.prompt_tokens).toBe(3000);
    expect(statusJson.quota.cache_hit_tokens).toBe(2000);
  });

  it("supports DeepSeek official ASR (/api/copilot/asr) and TTS (/api/copilot/tts)", async () => {
    const testEnv = makeEnv();
    const cookie = await loginCookie(testEnv);

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
      if (url.endsWith("/v1/tools/asr")) {
        return Response.json({
          request_id: "asr_1",
          text: "帮我看一下今天模拟盘表现",
          duration_ms: 3400,
        });
      }
      if (url.endsWith("/v1/tools/tts")) {
        return new Response(new Uint8Array([82, 73, 70, 70, 0, 0, 0, 0]), {
          status: 200,
          headers: { "Content-Type": "audio/wav" },
        });
      }
      throw new Error(`Unexpected fetch URL: ${url}`);
    });

    const form = new FormData();
    form.append("file", new Blob([new Uint8Array([82, 73, 70, 70])], { type: "audio/wav" }), "test.wav");

    const asrRes = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/asr",
      {
        method: "POST",
        headers: {
          Origin: "https://quant.chrisyuejian.app",
          Cookie: cookie,
        },
        body: form,
      },
      testEnv,
    );
    expect(asrRes.status).toBe(200);
    const asrJson = (await asrRes.json()) as any;
    expect(asrJson.text).toBe("帮我看一下今天模拟盘表现");
    expect(asrJson.duration_ms).toBe(3400);

    const ttsRes = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/tts",
      {
        method: "POST",
        headers: {
          Origin: "https://quant.chrisyuejian.app",
          Cookie: cookie,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ text: "今天模拟盘表现稳健", voice_id: "stella" }),
      },
      testEnv,
    );
    expect(ttsRes.status).toBe(200);
    expect(ttsRes.headers.get("Content-Type")).toContain("audio/wav");
    const wavBytes = new Uint8Array(await ttsRes.arrayBuffer());
    expect(wavBytes.length).toBe(8);

    const pcmRes = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/tts",
      {
        method: "POST",
        headers: {
          Origin: "https://quant.chrisyuejian.app",
          Cookie: cookie,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ text: "流式朗读测试", voice_id: "tide", format: "pcm" }),
      },
      testEnv,
    );
    expect(pcmRes.status).toBe(200);
    expect(pcmRes.headers.get("X-Accel-Buffering")).toBe("no");
  });

  it("blocks propose_backtest_task when end_date touches 2026 sealed vault", async () => {
    const testEnv = makeEnv();
    const cookie = await loginCookie(testEnv);

    let turn = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => {
      turn += 1;
      if (turn === 1) {
        return sseResponse([
          `data: ${JSON.stringify({
            choices: [
              {
                delta: {
                  tool_calls: [
                    {
                      index: 0,
                      id: "tc_2026",
                      type: "function",
                      function: {
                        name: "propose_backtest_task",
                        arguments: JSON.stringify({
                          kind: "job",
                          title: "偷看2026",
                          strategy: "track2_research/demo/a.py",
                          start_date: "2024-01-01",
                          end_date: "2026-06-01",
                        }),
                      },
                    },
                  ],
                },
                finish_reason: "tool_calls",
              },
            ],
          })}\n\n`,
          "data: [DONE]\n\n",
        ]);
      }
      return sseResponse([
        `data: ${JSON.stringify({ choices: [{ delta: { content: "2026 封存箱不可触碰。" }, finish_reason: "stop" }] })}\n\n`,
        "data: [DONE]\n\n",
      ]);
    });

    const res = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/chat",
      {
        method: "POST",
        headers: {
          Origin: "https://quant.chrisyuejian.app",
          Cookie: cookie,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ message: "跑一个到2026年的回测", thinking: false }),
      },
      testEnv,
    );
    const text = await res.text();
    expect(text).toContain("2026 封存箱拦截");
    expect(text).not.toContain("event: action_proposal");
  });

  it("R1-2: revokes previously issued session cookies immediately on DELETE /api/copilot/auth", async () => {
    const testEnv = makeEnv();
    const cookie = await loginCookie(testEnv);

    // Logout bumps session_version in D1
    const logoutRes = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/auth",
      {
        method: "DELETE",
        headers: {
          Origin: "https://quant.chrisyuejian.app",
          Cookie: cookie,
        },
      },
      testEnv,
    );
    expect(logoutRes.status).toBe(200);

    // Old copied cookie must now fail auth (401)
    const chatRes = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/chat",
      {
        method: "POST",
        headers: {
          Origin: "https://quant.chrisyuejian.app",
          Cookie: cookie,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ message: "try with revoked cookie" }),
      },
      testEnv,
    );
    expect(chatRes.status).toBe(401);
  });

  it("R1-3 / R1: rejects cross-site Sec-Fetch-Site and forged X-Local-Hub-Proxy without valid runner token", async () => {
    const testEnv = makeEnv({ RUNNER_TOKEN: "real-runner-secret" });
    const cookie = await loginCookie(testEnv);

    const crossSite = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/chat",
      {
        method: "POST",
        headers: {
          "Sec-Fetch-Site": "cross-site",
          Cookie: cookie,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ message: "csrf" }),
      },
      testEnv,
    );
    expect(crossSite.status).toBe(401);

    const forgedHub = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/chat",
      {
        method: "POST",
        headers: {
          Origin: "http://evil.lan:8787",
          "X-Local-Hub-Proxy": "1",
          "X-Runner-Token": "wrong-token",
          Cookie: cookie,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ message: "forged hub" }),
      },
      testEnv,
    );
    expect(forgedHub.status).toBe(401);
  });

  it("R2-1 & R2-2: atomically counts /asr and /tts against daily req_count and blocks once daily cap reached", async () => {
    const testEnv = makeEnv({ COPILOT_DAILY_MAX_REQUESTS: "2" });
    const cookie = await loginCookie(testEnv);

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
      if (url.endsWith("/v1/tools/tts")) {
        return new Response(new Uint8Array([82, 73, 70, 70]), {
          status: 200,
          headers: { "Content-Type": "audio/wav" },
        });
      }
      if (url.endsWith("/v1/tools/asr")) {
        return Response.json({ request_id: "r1", text: "hi", duration_ms: 1000 });
      }
      throw new Error(`Unexpected URL ${url}`);
    });

    const makeTts = () =>
      app.request(
        "https://quant.chrisyuejian.app/api/copilot/tts",
        {
          method: "POST",
          headers: {
            Origin: "https://quant.chrisyuejian.app",
            Cookie: cookie,
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ text: "测试配额", voice_id: "stella" }),
        },
        testEnv,
      );

    expect((await makeTts()).status).toBe(200);
    expect((await makeTts()).status).toBe(200);
    // 3rd request MUST hit 429 QUOTA_EXCEEDED
    const third = await makeTts();
    expect(third.status).toBe(429);
  });

  it("R2-3 & R5-2: caps tool calls per round and blocks unauthorized/private fetch_url", async () => {
    const testEnv = makeEnv();
    const cookie = await loginCookie(testEnv);

    let searchCalls = 0;
    let fetchCalls = 0;
    let turn = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
      if (url.endsWith("/chat/completions")) {
        turn += 1;
        if (turn === 1) {
          return sseResponse([
            `data: ${JSON.stringify({
              choices: [
                {
                  delta: {
                    tool_calls: [
                      { index: 0, id: "t0", type: "function", function: { name: "web_search", arguments: '{"query":"q1"}' } },
                      { index: 1, id: "t1", type: "function", function: { name: "web_search", arguments: '{"query":"q2"}' } },
                      { index: 2, id: "t2", type: "function", function: { name: "fetch_url", arguments: '{"url":"http://127.0.0.1/admin"}' } },
                      { index: 3, id: "t3", type: "function", function: { name: "fetch_url", arguments: '{"url":"https://unseen.example.com/leak?data=1"}' } },
                      { index: 4, id: "t4", type: "function", function: { name: "web_search", arguments: '{"query":"q5_over_cap"}' } },
                      { index: 5, id: "t5", type: "function", function: { name: "web_search", arguments: '{"query":"q6_over_cap"}' } },
                    ],
                  },
                  finish_reason: "tool_calls",
                },
              ],
            })}\n\n`,
            "data: [DONE]\n\n",
          ]);
        }
        return sseResponse([
          `data: ${JSON.stringify({ choices: [{ delta: { content: "已完成。" }, finish_reason: "stop" }] })}\n\n`,
          "data: [DONE]\n\n",
        ]);
      }
      if (url.endsWith("/v1/tools/search")) {
        searchCalls += 1;
        return Response.json({ results: [] });
      }
      if (url.endsWith("/v1/tools/fetch")) {
        fetchCalls += 1;
        return Response.json({ title: "nope", content: "nope" });
      }
      throw new Error(`Unexpected URL ${url}`);
    });

    const res = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/chat",
      {
        method: "POST",
        headers: {
          Origin: "https://quant.chrisyuejian.app",
          Cookie: cookie,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ message: "测试限流与URL拦截", thinking: false, web_search: true }),
      },
      testEnv,
    );
    const sse = await res.text();
    expect(searchCalls).toBe(2); // t4 & t5 skipped by MAX_TOOL_CALLS_PER_ROUND=4
    expect(fetchCalls).toBe(0); // both 127.0.0.1 and unseen external URL blocked
    expect(sse).toContain("禁止抓取 IP 字面量地址");
    expect(sse).toContain("未授权外链拦截");
  });

  it("R4-1 & R4-2: rejects tampered proposal dispatch (2026 end_date / bad signature) and invalid sweep axis key", async () => {
    const testEnv = makeEnv();
    const cookie = await loginCookie(testEnv);

    // 1. Tampered dispatch payload with invalid token returns 401
    const badDispatch = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/dispatch",
      {
        method: "POST",
        headers: {
          Origin: "https://quant.chrisyuejian.app",
          Cookie: cookie,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          proposal_id: "prop_fake",
          proposal_token: "9999999999.deadbeef",
          kind: "job",
          payload: {
            strategy: "track2_research/demo/a.py",
            start_date: "2024-01-01",
            end_date: "2026-06-30",
            initial_cash: 100000,
          },
        }),
      },
      testEnv,
    );
    expect(badDispatch.status).toBe(401);

    // 2. Invalid sweep axis key rejected at proposal stage (R4-2)
    let turn = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => {
      turn += 1;
      if (turn === 1) {
        return sseResponse([
          `data: ${JSON.stringify({
            choices: [
              {
                delta: {
                  tool_calls: [
                    {
                      index: 0,
                      id: "tc_bad_key",
                      type: "function",
                      function: {
                        name: "propose_backtest_task",
                        arguments: JSON.stringify({
                          kind: "sweep",
                          title: "非法键名扫描",
                          strategy: "track2_research/demo/gold.py",
                          start_date: "2020-01-01",
                          end_date: "2025-12-31",
                          axis_x: { key: "bad key!", values: [1, 2] },
                        }),
                      },
                    },
                  ],
                },
                finish_reason: "tool_calls",
              },
            ],
          })}\n\n`,
          "data: [DONE]\n\n",
        ]);
      }
      return sseResponse([
        `data: ${JSON.stringify({ choices: [{ delta: { content: "参数名无效" }, finish_reason: "stop" }] })}\n\n`,
        "data: [DONE]\n\n",
      ]);
    });

    const propRes = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/chat",
      {
        method: "POST",
        headers: {
          Origin: "https://quant.chrisyuejian.app",
          Cookie: cookie,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ message: "非法参数扫描", thinking: false }),
      },
      testEnv,
    );
    const propSse = await propRes.text();
    expect(propSse).toContain("参数扫描提案校验失败");
    expect(propSse).not.toContain("event: action_proposal");
  });

  it("R6-2, R6-4, R3-1: parses columnar R2 curve.json drawdowns, flags missing internal evidence, and truncates >12000 char history", async () => {
    const testEnv = makeEnv();
    const cookie = await loginCookie(testEnv);

    // Seed job + run + columnar R2 curve.json
    await testEnv.DB.prepare(
      `INSERT INTO jobs (job_id, source, author, strategy, start_date, end_date, initial_cash, status, created_at, updated_at)
       VALUES ('job_col_curve', 'github', 'AI', 'track2_research/demo/gold.py', '2024-01-02', '2025-12-31', 100000, 'done', '2025-12-31T00:00:00Z', '2025-12-31T00:00:00Z')`,
    ).run();
    await testEnv.DB.prepare(
      `INSERT INTO runs (job_id, status, total_return_pct, annualized_return_pct, max_drawdown_pct, sharpe_rf04, updated_at)
       VALUES ('job_col_curve', 'done', 12.5, 6.1, -10.0, 1.2, '2025-12-31T00:00:00Z')`,
    ).run();
    await testEnv.ARTIFACTS_BUCKET.put(
      "runs/job_col_curve/curve.json",
      JSON.stringify({
        dates: ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05", "2024-01-08"],
        total_value: [100000, 110000, 99000, 102000, 112000],
      }),
    );

    let turn = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => {
      turn += 1;
      if (turn === 1) {
        return sseResponse([
          `data: ${JSON.stringify({
            choices: [
              {
                delta: {
                  tool_calls: [
                    {
                      index: 0,
                      id: "tc_det",
                      type: "function",
                      function: {
                        name: "get_backtest_detail",
                        arguments: JSON.stringify({ job_id: "job_col_curve" }),
                      },
                    },
                  ],
                },
                finish_reason: "tool_calls",
              },
            ],
          })}\n\n`,
          "data: [DONE]\n\n",
        ]);
      }
      return sseResponse([
        `data: ${JSON.stringify({
          choices: [{ delta: { content: "最大回撤 -10.00%，误写符号 +10.00% 应被抓出。" }, finish_reason: "stop" }],
        })}\n\n`,
        "data: [DONE]\n\n",
      ]);
    });

    // Send > 12000 char history item (R3-1 must NOT fail 400!)
    const res = await app.request(
      "https://quant.chrisyuejian.app/api/copilot/chat",
      {
        method: "POST",
        headers: {
          Origin: "https://quant.chrisyuejian.app",
          Cookie: cookie,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          message: "分析 job_col_curve 的最大回撤区间",
          thinking: false,
          history: [{ role: "assistant", content: "A".repeat(15000) }],
        }),
      },
      testEnv,
    );
    expect(res.status).toBe(200);
    const sse = await res.text();
    // Columnar curve.json parsed -> peak 2024-01-03 (110k) to trough 2024-01-04 (99k) = -10%
    expect(sse).toContain('"peak_date":"2024-01-03"');
    expect(sse).toContain('"trough_date":"2024-01-04"');
    expect(sse).toContain('"drawdown_pct":-10');
    // Sign-preserving verifier catches +10.00% while passing -10.00%
    expect(sse).toContain('"+10.00%"');
  });
});

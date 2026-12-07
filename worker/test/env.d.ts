/// <reference types="@cloudflare/vitest-plugin/types" />
import type { Bindings } from "../src/types";
declare global {
  namespace Cloudflare {
    interface Env extends Bindings {
      MIGRATIONS: import("@cloudflare/vitest-plugin").D1Migration[];
    }
  }
}

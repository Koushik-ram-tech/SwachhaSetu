import { afterEach, describe, expect, it } from "vitest"
import { loadPublicConfig } from "../env.ts"

describe("loadPublicConfig", () => {
  afterEach(() => {
    delete window.__SWACHHASETU_CONFIG__
  })

  it("uses the browser origin for same-origin API configuration", () => {
    window.__SWACHHASETU_CONFIG__ = {
      supabaseUrl: "https://example.supabase.co",
      supabaseAnonKey: "public-anon",
      apiBaseUrl: "same-origin",
    }
    expect(loadPublicConfig().apiBaseUrl).toBe(window.location.origin)
  })
})

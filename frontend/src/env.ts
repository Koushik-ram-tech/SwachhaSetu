export type PublicConfig = {
  supabaseUrl: string
  supabaseAnonKey: string
  apiBaseUrl: string
}

declare global {
  interface Window {
    __SWACHHASETU_CONFIG__?: Partial<PublicConfig>
  }
}

export class ConfigError extends Error {
  constructor() {
    super("The application is missing its public configuration.")
    this.name = "ConfigError"
  }
}

function read(name: keyof PublicConfig, viteValue: string | undefined): string {
  const runtime = window.__SWACHHASETU_CONFIG__?.[name]?.trim()
  const fromEnv = viteValue?.trim()
  return runtime || fromEnv || ""
}

export function loadPublicConfig(): PublicConfig {
  const config = {
    supabaseUrl: read("supabaseUrl", import.meta.env.VITE_SUPABASE_URL),
    supabaseAnonKey: read("supabaseAnonKey", import.meta.env.VITE_SUPABASE_ANON_KEY),
    apiBaseUrl: read("apiBaseUrl", import.meta.env.VITE_API_BASE_URL),
  }
  if (!config.supabaseUrl || !config.supabaseAnonKey || !config.apiBaseUrl) {
    throw new ConfigError()
  }
  return config
}

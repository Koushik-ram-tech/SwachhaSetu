import { createClient } from "@supabase/supabase-js"
import { loadPublicConfig } from "../env.ts"

const config = loadPublicConfig()

export const supabase = createClient(config.supabaseUrl, config.supabaseAnonKey, {
  auth: {
    persistSession: true,
    autoRefreshToken: true,
    detectSessionInUrl: true,
  },
})

export const apiBaseUrl = config.apiBaseUrl

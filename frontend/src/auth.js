// Supabase Auth login (ADR-031). Without VITE_SUPABASE_URL the app runs with no login (local dev).

import { createClient } from '@supabase/supabase-js';

const url = import.meta.env.VITE_SUPABASE_URL;
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;

export const supabase = url && key ? createClient(url, key) : null;

// Prefilled on the login form so nobody has to remember them (product owner's choice).
export const LOGIN_EMAIL = import.meta.env.VITE_LOGIN_EMAIL || '';
export const LOGIN_PASSWORD = import.meta.env.VITE_LOGIN_PASSWORD || '';

export async function authHeader() {
  if (!supabase) return {};
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  return token ? { Authorization: `Bearer ${token}` } : {};
}

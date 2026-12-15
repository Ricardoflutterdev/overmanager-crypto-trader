/**
 * Carga y normaliza el estado real del bot para el frontend.
 *
 * Reglas:
 * - El servidor lee el estado desde la red interna o el disco del contenedor.
 * - El navegador NUNCA ve la IP del servidor ni credenciales.
 * - Si una fuente falla, se degrada con un estado vacío explícito en vez de inventar.
 */

import { readFile } from "node:fs/promises";

export interface BotState {
  as_of: string;
  symbol: string;
  pipeline: any;
  universo: any;
  cartera: any;
  operaciones: any[];
  curva: any[];
  config: any;
  hoy: any;
  estrategia: any;
  posiciones: any[];
}

export interface Backtest {
  rule: any;
  fee: number;
  risk_pct: number;
  generated_at: string;
  btc_full: any;
  btc_last_year: any;
  walk_forward: any;
  multi_symbol: any[];
  sensitivity: any[];
}

const STATE_URL = process.env.BOT_STATE_URL || "http://127.0.0.1:8898/api/state";
const VALIDATION_URL =
  process.env.BOT_VALIDATION_URL || "http://127.0.0.1:8898/api/validation";
const STATE_FILE = process.env.BOT_STATE_FILE || "/opt/data/crypto-trader/state/dashboard_state.json";
const VALIDATION_FILE =
  process.env.BOT_VALIDATION_FILE || "/opt/data/crypto-trader/state/validacion_final.json";

async function loadJson(url: string, file: string): Promise<any | null> {
  // 1) red interna (fuente viva)
  try {
    const ctl = AbortSignal.timeout(20000);
    const res = await fetch(url, { signal: ctl });
    if (res.ok) {
      const body = await res.json();
      if (body && Object.keys(body).length) return body;
    }
  } catch {
    /* se intenta el disco */
  }
  // 2) disco del contenedor
  try {
    const raw = await readFile(file, "utf8");
    const body = JSON.parse(raw);
    if (body && Object.keys(body).length) return body;
  } catch {
    /* sin dato */
  }
  return null;
}

export async function getBotState(): Promise<BotState | null> {
  return (await loadJson(STATE_URL, STATE_FILE)) as BotState | null;
}

export async function getBacktest(): Promise<Backtest | null> {
  return (await loadJson(VALIDATION_URL, VALIDATION_FILE)) as Backtest | null;
}

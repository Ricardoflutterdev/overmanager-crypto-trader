/**
 * Formateadores con convención Colombian/LatAm:
 * punto para miles, coma para decimales, y separador de miles.
 */

const nf = (min: number, max: number) =>
  new Intl.NumberFormat("es-CO", {
    minimumFractionDigits: min,
    maximumFractionDigits: max,
  });

export function num(v: number | null | undefined, dec = 2): string {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return "—";
  return nf(dec, dec).format(Number(v));
}

export function price(v: number | null | undefined): string {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return "—";
  return nf(2, 2).format(Number(v));
}

export function pct(v: number | null | undefined, dec = 2, sign = false): string {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return "—";
  const n = Number(v);
  const s = sign && n > 0 ? "+" : "";
  return `${s}${nf(dec, dec).format(n)} %`;
}

export function usd(v: number | null | undefined, dec = 2): string {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return "—";
  return `${nf(dec, dec).format(Number(v))} USDT`;
}

export function rValue(v: number | null | undefined): string {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return "—";
  const n = Number(v);
  return `${n > 0 ? "+" : ""}${nf(2, 2).format(n)} R`;
}

/** Timestamp ISO -> "18:29:50 UTC" */
export function clockUTC(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  const p = (x: number) => String(x).padStart(2, "0");
  return `${p(d.getUTCHours())}:${p(d.getUTCMinutes())}:${p(d.getUTCSeconds())} UTC`;
}

/** Timestamp ISO -> "2026-12-15" */
export function dateUTC(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toISOString().slice(0, 10);
}

/** Timestamp ISO -> "2026-12-15 20:47 UTC" */
export function stampUTC(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  const p = (x: number) => String(x).padStart(2, "0");
  return `${d.toISOString().slice(0, 10)} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())} UTC`;
}

export function signClass(v: number | null | undefined): string {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return "muted";
  const n = Number(v);
  if (n > 0) return "pos";
  if (n < 0) return "neg";
  return "muted";
}

/** Traduce el veredicto en inglés del motor a español. */
export function verdictEs(text: string | null | undefined): string {
  if (!text) return "Sin veredicto";
  const t = String(text);
  const rules: Array<[RegExp, string]> = [
    [/close to break-even/i, "Cerca del equilibrio"],
    [/break-?even/i, "Cerca del equilibrio"],
    [/target has to come first/i, "el objetivo tiene que llegar primero"],
    [/stop has to come first/i, "el stop tiene que llegar primero"],
    [/strongly favors the target/i, "favorece claramente el objetivo"],
    [/strongly favors the stop/i, "favorece claramente el stop"],
    [/favors the target/i, "favorece el objetivo"],
    [/favors the stop/i, "favorece el stop"],
    [/target first/i, "objetivo primero"],
    [/stop first/i, "stop primero"],
  ];
  let out = t;
  for (const [re, rep] of rules) out = out.replace(re, rep);
  out = out.replace(/\bthe\b/g, "el").replace(/\bwith\b/g, "con");
  return out.charAt(0).toUpperCase() + out.slice(1);
}

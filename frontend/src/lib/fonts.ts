/**
 * Fuentes autoalojadas: el panel no debe depender de un CDN externo.
 * Inter y JetBrains Mono se descargan de Google Fonts y se guardan en public/.
 *
 * Si no estan descargadas, el CSS usa la pila de sistema (fallback) sin romper.
 */
import { existsSync } from "node:fs";
import { readdir } from "node:fs/promises";

const FONT_DIR = "/opt/data/trading-bot-astro/public/fonts";

export async function listFonts(): Promise<string[]> {
  try {
    if (!existsSync(FONT_DIR)) return [];
    const files = await readdir(FONT_DIR);
    return files.filter((f) => /\.(woff2|woff)$/i.test(f));
  } catch {
    return [];
  }
}

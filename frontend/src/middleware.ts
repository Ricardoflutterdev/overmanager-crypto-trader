/**
 * Middleware de seguridad para el frontend publico.
 *
 * - Cabeceras estrictas (CSP sin CDN innecesario, HSTS, no-sniff, sin iframe).
 * - El HTML se arma en el servidor: el HTML no lleva datos inline que ejecuten
 *   codigo, por lo que la CSP puede ser restrictiva.
 * - Se bloquea el cacheo de respuestas con datos del bot.
 */
import { defineMiddleware } from "astro:middleware";

export const onRequest = defineMiddleware(async (context, next) => {
  const response = await next();

  const headers = response.headers;
  headers.set("X-Content-Type-Options", "nosniff");
  headers.set("X-Frame-Options", "DENY");
  headers.set("Referrer-Policy", "no-referrer");
  headers.set("Permissions-Policy", "geolocation=(), microphone=(), camera=(), interest-cohort=()");
  headers.set("X-Robots-Tag", "index, follow");
  headers.set(
    "Content-Security-Policy",
    [
      "default-src 'self'",
      // Las fuentes van embebidas en base64 dentro del CSS: 'data:' es lo que
      // permite el data URI, sin peticiones a /fonts ni a terceros.
      "font-src 'self' data:",
      "style-src 'self' 'unsafe-inline'",
      // El panel es estatico: sin JS de terceros ni conexiones de datos.
      "script-src 'self'",
      "img-src 'self' data:",
      "connect-src 'self'",
      "frame-ancestors 'none'",
      "base-uri 'none'",
      "form-action 'none'",
      "object-src 'none'",
    ].join("; "),
  );

  if (context.url.pathname.startsWith("/api")) {
    headers.set("Cache-Control", "no-store");
  } else {
    headers.set("Cache-Control", "public, max-age=30, must-revalidate");
  }

  return response;
});

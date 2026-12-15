# Publicar el panel en proyectosdealcatraz.com/traiding-bot.html

## Opcion A — Panel Hestia (recomendada si el dominio ya esta en Hestia)

1. Entra al panel: https://<IP-del-servidor>:8083
2. Menu **Web** -> anade un web domain `proyectosdealcatraz.com` (si no existe).
3. En **Edit** del web domain, cambia la plantilla a una de proxy o anade un
   bloque `location` para `/traiding-bot.html` que apunte a
   `http://172.18.0.3:8899/traiding-bot.html`.
   Snippet listo en `nginx-snippet.conf`.
4. Activa **SSL / Let's Encrypt** para el dominio y marca `Force HTTPS`.
5. Verifica con:
   `curl -I https://proyectosdealcatraz.com/traiding-bot.html`

## Opcion B — nginx directo en el host Contabo

1. Copia `nginx-snippet.conf` a `/etc/nginx/conf.d/proyectosdealcatraz.com.conf`.
2. Publica el build estatico en `/opt/overmanager/shared/public/traiding-bot/`.
3. Emite el certificado:
   `certbot --nginx -d proyectosdealcatraz.com`
4. `nginx -t && systemctl reload nginx`
5. Verifica con:
   `curl -I https://proyectosdealcatraz.com/traiding-bot.html`

## Nota sobre el nombre de la ruta

La ruta pedida es `/traiding-bot.html` (con "i"), y es la que sirve el frontend.
Astro no puede generar un archivo con doble extension: la ruta real que
responde es `/traiding-bot.html` (verificado con HTTP 200).

FROM nginxinc/nginx-unprivileged:1.27-alpine

COPY --chown=nginx:nginx security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY --chown=nginx:nginx nginx.conf /etc/nginx/conf.d/default.conf
COPY --chown=nginx:nginx index.html manifest.webmanifest sw.js /usr/share/nginx/html/
COPY --chown=nginx:nginx css /usr/share/nginx/html/css
COPY --chown=nginx:nginx js /usr/share/nginx/html/js
COPY --chown=nginx:nginx icons /usr/share/nginx/html/icons
COPY --chown=nginx:nginx images /usr/share/nginx/html/images
COPY --chown=nginx:nginx about /usr/share/nginx/html/about
COPY --chown=nginx:nginx api-docs /usr/share/nginx/html/api-docs

EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=3s --start-period=5s --retries=3 \
    CMD wget -qO- http://127.0.0.1:8080/ >/dev/null 2>&1 || exit 1

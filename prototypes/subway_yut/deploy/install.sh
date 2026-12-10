#!/bin/sh
set -eu
stage=/home/ubuntu/subway-yut-review
site=/etc/nginx/sites-available/subway-yut
link=/etc/nginx/sites-enabled/subway-yut
test ! -e /opt/subway-yut
test ! -e "$site"
test ! -e "$link"
test ! -e /etc/systemd/system/subway-yut.service
if ss -ltn | grep -q ':8012 '; then echo 'Port 8012 occupied'; exit 1; fi
rollback() {
    rm -f "$link"
    nginx -t && systemctl reload nginx
    systemctl disable --now subway-yut.service || true
}
trap rollback EXIT
install -d -m 755 /opt/subway-yut /var/www/subway-yut-acme
install -m 644 "$stage/server.py" /opt/subway-yut/server.py
install -m 644 "$stage/deploy/subway-yut.service" /etc/systemd/system/subway-yut.service
systemd-analyze verify /etc/systemd/system/subway-yut.service
systemctl daemon-reload
systemctl enable --now subway-yut.service
sleep 1
curl --fail --max-time 5 http://127.0.0.1:8012/health
install -m 644 "$stage/deploy/nginx-http.conf" "$site"
ln -s "$site" "$link"
nginx -t
systemctl reload nginx
certbot certonly --webroot -w /var/www/subway-yut-acme -d subway-yut.43-200-27-67.sslip.io --non-interactive --deploy-hook 'systemctl reload nginx'
install -m 644 "$stage/deploy/nginx.conf" "$site"
nginx -t
systemctl reload nginx
# Reload signals are asynchronous; allow new TLS workers to become ready.
curl --fail --retry 5 --retry-all-errors --retry-delay 1 --max-time 15 https://subway-yut.43-200-27-67.sslip.io/health
systemctl is-enabled subway-yut.service
systemctl is-active subway-yut.service
trap - EXIT

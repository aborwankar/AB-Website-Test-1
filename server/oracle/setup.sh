#!/usr/bin/env bash
# Oracle web server setup (Ubuntu 24.04, arm64, 1 OCPU / 6 GB). Safe to run again.
# Run as root; .github/workflows/oracle-server.yml does this over SSH.
# Logs are public: print no IP addresses, hostnames or secrets.
set -euo pipefail

SRC="$(cd "$(dirname "$0")" && pwd)"
# Every WordPress host the server serves (editing copies). Public sites are static and not served here.
HOSTS=(wp.ankurborwankar.com wp.dictummedia.com wp.borwankarlaw.com wp.prenupindia.com mcb.dictummedia.com wp.indusdictum.com wp.dictumnews.com)
PHP=8.3
export DEBIAN_FRONTEND=noninteractive
[ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }

step() { echo "== $*"; }

# First boot may still be installing packages.
cloud-init status --wait >/dev/null 2>&1 || true

step "packages"
quiet() { "$@" >>/var/log/oracle-setup.log 2>&1 || { echo "failed: $1 $2 (details in /var/log/oracle-setup.log on the server)"; exit 1; }; }
quiet apt-get -o DPkg::Lock::Timeout=600 update
quiet apt-get -o DPkg::Lock::Timeout=600 install -y \
  nginx mariadb-server redis-server ssl-cert cron curl unzip fail2ban unattended-upgrades \
  php$PHP-fpm php$PHP-cli php$PHP-mysql php$PHP-curl php$PHP-gd php$PHP-mbstring \
  php$PHP-xml php$PHP-zip php$PHP-intl php$PHP-bcmath php$PHP-soap php-imagick php-redis

step "time, swap"
timedatectl set-timezone Asia/Kolkata
if ! swapon --show=NAME --noheadings | grep -qx /swapfile; then
  [ -f /swapfile ] || fallocate -l 2G /swapfile
  chmod 600 /swapfile; mkswap /swapfile >/dev/null; swapon /swapfile
fi
grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
echo 'vm.swappiness=10' > /etc/sysctl.d/60-web.conf && sysctl -q --system

step "SSH: keys only, no root"
printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n' \
  > /etc/ssh/sshd_config.d/00-hardening.conf
sshd -t && systemctl reload ssh

step "firewall (iptables; ufw is unsafe on Oracle's Ubuntu image)"
if ! iptables -C INPUT -p tcp -m multiport --dports 80,443 -m conntrack --ctstate NEW -j ACCEPT 2>/dev/null; then
  iptables -I INPUT 1 -p tcp -m multiport --dports 80,443 -m conntrack --ctstate NEW -j ACCEPT
  netfilter-persistent save >/dev/null 2>&1
fi

step "fail2ban, automatic security updates (reboot 03:30 IST when needed)"
printf '[sshd]\nenabled = true\nbackend = systemd\nmaxretry = 5\nbantime = 1h\n' > /etc/fail2ban/jail.d/sshd.local
systemctl enable -q fail2ban && systemctl restart fail2ban
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'CONF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
CONF
cat > /etc/apt/apt.conf.d/52web-reboot <<'CONF'
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-Time "03:30";
CONF

step "MariaDB"
cat > /etc/mysql/mariadb.conf.d/60-web.cnf <<'CONF'
[mysqld]
bind-address = 127.0.0.1
innodb_buffer_pool_size = 1G
innodb_buffer_pool_dump_at_shutdown = ON
innodb_buffer_pool_load_at_startup = ON
max_connections = 60
CONF
systemctl enable -q mariadb && systemctl restart mariadb

step "Redis"
mkdir -p /etc/redis/conf.d
printf 'maxmemory 256mb\nmaxmemory-policy allkeys-lru\n' > /etc/redis/conf.d/web.conf
grep -q '^include /etc/redis/conf.d/web.conf' /etc/redis/redis.conf || echo 'include /etc/redis/conf.d/web.conf' >> /etc/redis/redis.conf
chown -R redis:redis /etc/redis/conf.d
systemctl enable -q redis-server && systemctl restart redis-server

step "PHP-FPM"
cat > /etc/php/$PHP/fpm/pool.d/www.conf <<CONF
[www]
user = www-data
group = www-data
listen = /run/php/php$PHP-fpm.sock
listen.owner = www-data
listen.group = www-data
pm = static
pm.max_children = 10
pm.max_requests = 1000
CONF
cat > /etc/php/$PHP/fpm/conf.d/60-web.ini <<'CONF'
memory_limit = 512M
upload_max_filesize = 128M
post_max_size = 128M
max_execution_time = 300
max_input_vars = 5000
opcache.memory_consumption = 256
opcache.max_accelerated_files = 30000
expose_php = Off
CONF
systemctl enable -q php$PHP-fpm && systemctl restart php$PHP-fpm

step "Nginx and HTTPS for the wp. hosts"
install -d -m 755 /etc/ssl/web
rm -f /etc/nginx/sites-enabled/default
printf 'server_tokens off;\nclient_max_body_size 128M;\n' > /etc/nginx/conf.d/web.conf
cat > /etc/nginx/sites-available/000-catchall <<'CONF'
server {
  listen 80 default_server;
  listen 443 ssl http2 default_server;
  ssl_certificate /etc/ssl/certs/ssl-cert-snakeoil.pem;
  ssl_certificate_key /etc/ssl/private/ssl-cert-snakeoil.key;
  return 444;
}
CONF
ln -sf /etc/nginx/sites-available/000-catchall /etc/nginx/sites-enabled/
for host in "${HOSTS[@]}"; do
  root="/var/www/$host"; key="/etc/ssl/web/$host.key"; csr="/etc/ssl/web/$host.csr"
  install -d -o www-data -g www-data "$root"
  # The private key is created here and never leaves the server. Only the CSR is shared.
  [ -f "$key" ] || (umask 077; openssl genrsa -out "$key" 2048 2>/dev/null)
  [ -f "$csr" ] || openssl req -new -key "$key" -subj "/CN=$host" -addext "subjectAltName=DNS:$host" -out "$csr"
  # Use the Cloudflare Origin certificate once it is committed; self-signed until then.
  if [ -f "$SRC/certs/$host.pem" ]; then
    install -m 644 "$SRC/certs/$host.pem" "/etc/ssl/web/$host.pem"
    crt="/etc/ssl/web/$host.pem"; crtkey="$key"
  else
    crt=/etc/ssl/certs/ssl-cert-snakeoil.pem; crtkey=/etc/ssl/private/ssl-cert-snakeoil.key
  fi
  cat > "/etc/nginx/sites-available/$host" <<CONF
server {
  listen 80;
  server_name $host;
  return 301 https://\$host\$request_uri;
}
server {
  listen 443 ssl http2;
  server_name $host;
  ssl_certificate $crt;
  ssl_certificate_key $crtkey;
  root $root;
  index index.php index.html;
  add_header X-Robots-Tag "noindex, nofollow" always;
  location / { try_files \$uri \$uri/ /index.php?\$args; }
  location ~ /\.(?!well-known) { deny all; }
  location = /xmlrpc.php { deny all; }
  location ~* /wp-content/uploads/.*\.php\$ { deny all; }
  location ~ \.php\$ {
    include snippets/fastcgi-php.conf;
    fastcgi_pass unix:/run/php/php$PHP-fpm.sock;
    fastcgi_read_timeout 300;
  }
}
CONF
  ln -sf "/etc/nginx/sites-available/$host" /etc/nginx/sites-enabled/
done
nginx -t -q
systemctl enable -q nginx && systemctl reload-or-restart nginx

step "WP-CLI"
if [ ! -x /usr/local/bin/wp ]; then
  tmp="$(mktemp -d)"
  base=https://raw.githubusercontent.com/wp-cli/builds/gh-pages/phar
  curl -fsSL -o "$tmp/wp-cli.phar" "$base/wp-cli.phar"
  curl -fsSL -o "$tmp/sum" "$base/wp-cli.phar.sha512"
  echo "$(awk '{print $1}' "$tmp/sum")  $tmp/wp-cli.phar" | sha512sum -c --quiet
  install -m 755 "$tmp/wp-cli.phar" /usr/local/bin/wp
  rm -rf "$tmp"
fi

step "system cron for WordPress (every 5 minutes)"
cat > /usr/local/bin/wp-cron-all <<'CRON'
#!/bin/sh
for c in /var/www/*/wp-config.php; do
  [ -f "$c" ] && /usr/local/bin/wp --path="$(dirname "$c")" cron event run --due-now --quiet
done
CRON
chmod 755 /usr/local/bin/wp-cron-all
echo '*/5 * * * * www-data /usr/local/bin/wp-cron-all >/dev/null 2>&1' > /etc/cron.d/wordpress
systemctl enable -q cron

step "checks"
for s in nginx php$PHP-fpm mariadb redis-server fail2ban cron; do
  printf '%-14s %s\n' "$s" "$(systemctl is-active "$s")"
done
/usr/local/bin/wp --allow-root --version
sleep 20
free -m | awk '/^Mem:/ {u=$2-$7; printf "memory used: %d MB of %d MB (%d%%); Oracle idle line is 20%%\n", u, $2, u*100/$2}'
[ -f /var/run/reboot-required ] && echo "reboot pending: happens at 03:30 IST"
echo done

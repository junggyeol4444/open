#!/usr/bin/env bash
# 시험용 진짜 메일 서버 (리눅스): Dovecot(IMAP 993, SSL) + Postfix(SMTP 587, STARTTLS + 로그인)
# 자비스 메일 부품을 가짜가 아닌 진짜 IMAP/SMTP 서버에 붙여 보려고 쓴다. 실제 메일은 밖으로 안 나감 (localhost 만).
# 쓰기: sudo bash tests/mailserver/setup.sh  -> 인증서 경로를 출력
set -euo pipefail
USER_NAME=jarvistest
PASS='app-pass-1234'
CERT=/etc/ssl/certs/jarvis-test.pem
KEY=/etc/ssl/private/jarvis-test.key

export DEBIAN_FRONTEND=noninteractive
if ! command -v dovecot >/dev/null || ! command -v postfix >/dev/null; then
  echo "postfix postfix/main_mailer_type select Local only" | debconf-set-selections
  echo "postfix postfix/mailname string localhost" | debconf-set-selections
  apt-get update -q && apt-get install -y -q dovecot-imapd postfix openssl
fi

id "$USER_NAME" >/dev/null 2>&1 || useradd -m -s /bin/bash "$USER_NAME"
echo "$USER_NAME:$PASS" | chpasswd
# 다른 시험 사용자 (받는 사람, 답장 받을 사람)
for u in jarvisfriend boss; do
  id "$u" >/dev/null 2>&1 || useradd -m -s /bin/bash "$u"
  echo "$u:$PASS" | chpasswd
done

openssl req -x509 -newkey rsa:2048 -nodes -keyout "$KEY" -out "$CERT" -days 3 \
  -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" 2>/dev/null
chmod 600 "$KEY"; chmod 644 "$CERT"

cat > /etc/dovecot/conf.d/99-jarvis-test.conf <<CONF
protocols = imap
listen = 127.0.0.1
ssl = required
ssl_cert = <$CERT
ssl_key = <$KEY
mail_location = maildir:~/Maildir
auth_mechanisms = plain login
service auth {
  unix_listener /var/spool/postfix/private/auth {
    mode = 0660
    user = postfix
    group = postfix
  }
}
CONF

postconf -e "inet_interfaces = loopback-only" "mydestination = localhost, localhost.localdomain, jarvis.test" \
  "home_mailbox = Maildir/" "smtpd_tls_cert_file = $CERT" "smtpd_tls_key_file = $KEY" \
  "smtpd_tls_security_level = may" "smtpd_sasl_type = dovecot" "smtpd_sasl_path = private/auth" \
  "smtpd_relay_restrictions = permit_sasl_authenticated, permit_mynetworks, reject_unauth_destination" \
  "myhostname = localhost" "compatibility_level = 3.6"
postconf -M submission/inet="submission inet n - y - - smtpd"
postconf -P "submission/inet/syslog_name=postfix/submission" "submission/inet/smtpd_tls_security_level=encrypt" \
  "submission/inet/smtpd_sasl_auth_enable=yes" "submission/inet/smtpd_client_restrictions=permit_sasl_authenticated,reject"

(dovecot stop 2>/dev/null || true); sleep 1; dovecot </dev/null >/dev/null 2>&1
(postfix stop 2>/dev/null || true); postfix start </dev/null >/dev/null 2>&1
sleep 2
# 받은편지함에 시험 메일 하나 넣기 (로컬 배달)
printf 'From: Kim Team <boss@jarvis.test>\nTo: %s@jarvis.test\nMessage-ID: <first@jarvis.test>\nSubject: =?UTF-8?B?%s?=\nMIME-Version: 1.0\nContent-Type: text/plain; charset=UTF-8\nContent-Transfer-Encoding: 8bit\n\n%s\n' \
  "$USER_NAME" "$(printf '내일 회의 자료' | base64)" "내일 10시까지 자료 부탁해요" | /usr/sbin/sendmail -t
sleep 3
echo "CERT=$CERT"

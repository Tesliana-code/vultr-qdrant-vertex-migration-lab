#!/usr/bin/env bash
set -euo pipefail
umask 077

[[ $# -eq 1 ]] || {
    echo "Usage: $0 /absolute/path/to/security-directory"
    exit 1
}

mkdir -m 700 -- "$1"
cd -- "$1"

openssl req -x509 -newkey rsa:3072 -nodes \
    -sha256 -days 90 \
    -subj "/CN=Qdrant Lab CA" \
    -addext "basicConstraints=critical,CA:TRUE" \
    -addext "keyUsage=critical,keyCertSign,cRLSign" \
    -keyout ca.key -out ca.crt

openssl req -new -newkey rsa:2048 -nodes \
    -subj "/CN=qdrant.qdrant.svc.cluster.local" \
    -keyout tls.key -out tls.csr

SAN="DNS:qdrant,DNS:qdrant.qdrant,DNS:qdrant.qdrant.svc,DNS:qdrant.qdrant.svc.cluster.local"

for i in 0 1 2; do
    SAN="$SAN,DNS:qdrant-$i"
    for suffix in qdrant-headless \
        qdrant-headless.qdrant \
        qdrant-headless.qdrant.svc \
        qdrant-headless.qdrant.svc.cluster.local; do
        SAN="$SAN,DNS:qdrant-$i.$suffix"
    done
done

cat > tls.ext <<EOF
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth,clientAuth
subjectAltName=$SAN
EOF

openssl x509 -req -in tls.csr \
    -CA ca.crt -CAkey ca.key -CAcreateserial \
    -out tls.crt -days 30 -sha256 -extfile tls.ext

openssl verify -CAfile ca.crt -purpose sslserver tls.crt
openssl verify -CAfile ca.crt -purpose sslclient tls.crt

IFS=',' read -ra HOSTS <<< "$SAN"
[[ "${#HOSTS[@]}" -eq 19 ]]

for host in "${HOSTS[@]}"; do
    openssl verify -CAfile ca.crt \
        -verify_hostname "${host#DNS:}" tls.crt
done

openssl rand -hex 32 | tr -d '\n' > api-key
[[ "$(wc -c < api-key)" -eq 64 ]]

echo "PASS: ARTICLE_TLS_GENERATION"

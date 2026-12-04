# VCD-2105 — Article validation

Date: 2026-12-04

## Helm configuration

- Chart version: 1.20.2
- Helm lint: PASS
- Original manifest reproduction: PASS
- Consolidated article values: PASS
- Byte-for-byte manifest comparison: PASS

Chart SHA-256:
06cc84d863f38ada32d27e3c1475d70445f16a195a4e9a65f46bf6c0dedf84e7

Rendered manifest SHA-256:
103ad94a76b3aa7bec4ff32079e91db385c72fd4e4831af802f865adbd63df8e

## Network policy

Original ingress policy and subsequent peer REST
recovery policy exercised on VKE.

The consolidated article policy has not been
independently deployed.

## HTTPS client validation

curl: 8.5.0
TLS backend: OpenSSL 3.0.13

Local HTTPS transport test:
- Certificate verification: PASS
- DNS hostname resolution: PASS
- API key header via stdin: PASS
- HTTP response: 200

Validation marker:
PASS: ARTICLE_CURL_TRANSPORT

The transport test used a local HTTPS test server
and a temporary API key.

Actual Qdrant cluster responses are preserved in
the original VKE peer-auth evidence directory.

## Scope

No additional cloud resources provisioned.
No new cloud expenditure.
The consolidated article procedure has not been
rerun end-to-end on VKE.

## TLS generation validation

- Bash syntax validation: PASS
- Certificate chain: PASS
- Server authentication purpose: PASS
- Client authentication purpose: PASS
- All 19 DNS SAN hostname checks: PASS
- API key length: PASS
- Original TLS extensions comparison: byte-for-byte PASS

Validation markers:

PASS: ARTICLE_TLS_GENERATION
PASS: ORIGINAL_TLS_EXT_EQUIVALENCE
ARTICLE_TLS_SYNC_PASS

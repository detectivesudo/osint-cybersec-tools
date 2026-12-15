#!/usr/bin/env python3
import argparse
import datetime
import json
import socket
import ssl
import sys

try:
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    HAS_CRYPTOGRAPHY = True
except ImportError:
    HAS_CRYPTOGRAPHY = False


def handshake(host: str, port: int, timeout: float, verify: bool):
    ctx = ssl.create_default_context()
    if not verify:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    with socket.create_connection((host, port), timeout=timeout) as raw_sock:
        with ctx.wrap_socket(raw_sock, server_hostname=host) as tls_sock:
            return (tls_sock.getpeercert(binary_form=True), tls_sock.getpeercert(),
                    tls_sock.version(), tls_sock.cipher())


def name_attr(name, oid) -> str:
    attrs = name.get_attributes_for_oid(oid)
    return attrs[0].value if attrs else ""


def get_cert_info(host: str, port: int, timeout: float) -> dict:
    verified, verify_error = True, None
    try:
        der_cert, dict_cert, tls_version, cipher = handshake(host, port, timeout, verify=True)
    except ssl.SSLCertVerificationError as e:
        verified, verify_error = False, e.verify_message
        # Unverified handshake still yields the DER cert; dict form is empty under CERT_NONE.
        der_cert, dict_cert, tls_version, cipher = handshake(host, port, timeout, verify=False)

    info: dict = {
        "host": host,
        "port": port,
        "verified": verified,
        "verify_error": verify_error,
        "tls_version": tls_version,
        "cipher_suite": cipher[0] if cipher else None,
        "key_bits": None,
        "subject_cn": None,
        "sans": [],
        "issuer": None,
        "not_before": None,
        "not_after": None,
        "serial_number": None,
        "signature_algorithm": None,
        "days_until_expiry": None,
        "expired": False,
    }

    not_after = None
    if dict_cert:
        subject = dict(x[0] for x in dict_cert.get("subject", []))
        info["subject_cn"] = subject.get("commonName", "")
        issuer = dict(x[0] for x in dict_cert.get("issuer", []))
        info["issuer"] = issuer.get("organizationName") or issuer.get("commonName", "")
        info["not_before"] = dict_cert.get("notBefore", "")
        info["not_after"] = dict_cert.get("notAfter", "")
        info["sans"] = [v for t, v in dict_cert.get("subjectAltName", []) if t == "DNS"]
        if info["not_after"]:
            try:
                not_after = datetime.datetime.strptime(
                    info["not_after"], "%b %d %H:%M:%S %Y %Z"
                ).replace(tzinfo=datetime.timezone.utc)
            except ValueError:
                pass

    if HAS_CRYPTOGRAPHY and der_cert:
        try:
            cert = x509.load_der_x509_certificate(der_cert)
            info["serial_number"] = str(cert.serial_number)
            hash_alg = cert.signature_hash_algorithm
            info["signature_algorithm"] = hash_alg.name if hash_alg else None
            info["key_bits"] = getattr(cert.public_key(), "key_size", None)
            if not dict_cert:
                info["subject_cn"] = name_attr(cert.subject, NameOID.COMMON_NAME)
                info["issuer"] = (name_attr(cert.issuer, NameOID.ORGANIZATION_NAME)
                                  or name_attr(cert.issuer, NameOID.COMMON_NAME))
                info["not_before"] = cert.not_valid_before_utc.strftime("%b %d %H:%M:%S %Y GMT")
                info["not_after"] = cert.not_valid_after_utc.strftime("%b %d %H:%M:%S %Y GMT")
                not_after = cert.not_valid_after_utc
                try:
                    ext = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName)
                    info["sans"] = ext.value.get_values_for_type(x509.DNSName)
                except x509.ExtensionNotFound:
                    pass
        except Exception:
            pass

    if not_after:
        delta = (not_after - datetime.datetime.now(datetime.timezone.utc)).days
        info["days_until_expiry"] = delta
        info["expired"] = delta < 0

    return info


def main():
    parser = argparse.ArgumentParser(description="Inspect TLS/SSL certificate details for a host.")
    parser.add_argument("host", help="Target hostname")
    parser.add_argument("--port", type=int, default=443, help="Target port (default: 443)")
    parser.add_argument("--timeout", type=float, default=5.0, metavar="SECS",
                        help="Connection timeout (default: 5)")
    parser.add_argument("--expiry-days", type=int, default=30, metavar="N",
                        help="Warn if cert expires within N days (default: 30)")
    parser.add_argument("--output", metavar="FILE", help="Write results as JSON to FILE")
    args = parser.parse_args()

    if not HAS_CRYPTOGRAPHY:
        print("[!] cryptography package not installed — key size, signature algorithm and")
        print("    details of unverifiable certs unavailable. Run: pip install cryptography\n")

    try:
        info = get_cert_info(args.host, args.port, args.timeout)
    except ssl.SSLError as e:
        sys.exit(f"SSL error: {e}")
    except socket.gaierror as e:
        sys.exit(f"DNS resolution failed: {e}")
    except ConnectionRefusedError:
        sys.exit(f"Connection refused to {args.host}:{args.port}")
    except Exception as e:
        sys.exit(f"Error: {e}")

    print(f"Host:        {info['host']}:{info['port']}")
    print(f"TLS version: {info['tls_version']}")
    print(f"Cipher:      {info['cipher_suite']}")
    print(f"Subject CN:  {info['subject_cn']}")
    print(f"SANs:        {', '.join(info['sans']) or '(none)'}")
    print(f"Issuer:      {info['issuer']}")
    if info.get("key_bits"):
        print(f"Key size:    {info['key_bits']} bits")
    if info.get("signature_algorithm"):
        print(f"Signature:   {info['signature_algorithm']}")
    print(f"Valid from:  {info['not_before']}")
    print(f"Valid until: {info['not_after']}")

    if not info["verified"]:
        print(f"\n[!] Verification failed: {info['verify_error']}")

    days = info.get("days_until_expiry")
    if days is not None:
        if info["expired"]:
            print(f"\n[!] CERTIFICATE EXPIRED ({abs(days)} days ago)")
        elif days <= args.expiry_days:
            print(f"\n[!] Certificate expires in {days} days (threshold: {args.expiry_days})")
        else:
            print(f"\n[OK] Certificate valid for {days} more days")

    if args.output:
        with open(args.output, "w") as f:
            json.dump(info, f, indent=2)
        print(f"\nResults saved to {args.output}")


if __name__ == "__main__":
    main()

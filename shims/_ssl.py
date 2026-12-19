"""Stub of CPython's ``_ssl`` extension for wasm32-wasip2.

There is no OpenSSL in this build, so the stdlib ``ssl`` module would fail at
``import _ssl``. TLS is not needed in-guest: outbound HTTPS goes through the
``wasi:http/outgoing-handler`` import, and the host terminates TLS. This stub
only has to be importable and let ``ssl.SSLContext`` objects be created and
configured (httpx/urllib3/websockets do that at import or client-creation
time). Anything that tries to actually wrap a socket raises ``SSLError``.
"""

OPENSSL_VERSION_NUMBER = 0x30000000
OPENSSL_VERSION_INFO = (3, 0, 0, 0, 0)
OPENSSL_VERSION = "wasi-stub (no OpenSSL)"
_OPENSSL_API_VERSION = OPENSSL_VERSION_INFO
_DEFAULT_CIPHERS = "DEFAULT"

HAS_SNI = True
HAS_ECDH = True
HAS_NPN = False
HAS_ALPN = True
HAS_SSLv2 = False
HAS_SSLv3 = False
HAS_TLSv1 = True
HAS_TLSv1_1 = True
HAS_TLSv1_2 = True
HAS_TLSv1_3 = True
HAS_PSK = False
HAS_PHA = True
HAS_NEVER_CHECK_COMMON_NAME = True

# --- exceptions -------------------------------------------------------------


class SSLError(OSError):
    pass


class SSLZeroReturnError(SSLError):
    pass


class SSLWantReadError(SSLError):
    pass


class SSLWantWriteError(SSLError):
    pass


class SSLSyscallError(SSLError):
    pass


class SSLEOFError(SSLError):
    pass


class SSLCertVerificationError(SSLError, ValueError):
    pass


# --- constants --------------------------------------------------------------

PROTOCOL_SSLv23 = 2
PROTOCOL_TLS = 2
PROTOCOL_TLSv1 = 3
PROTOCOL_TLSv1_1 = 4
PROTOCOL_TLSv1_2 = 5
PROTOCOL_TLS_CLIENT = 16
PROTOCOL_TLS_SERVER = 17

PROTO_MINIMUM_SUPPORTED = -2
PROTO_SSLv3 = 0x300
PROTO_TLSv1 = 0x301
PROTO_TLSv1_1 = 0x302
PROTO_TLSv1_2 = 0x303
PROTO_TLSv1_3 = 0x304
PROTO_MAXIMUM_SUPPORTED = -1

OP_ALL = 0x80000BFF
OP_NO_SSLv2 = 0x0
OP_NO_SSLv3 = 0x02000000
OP_NO_TLSv1 = 0x04000000
OP_NO_TLSv1_1 = 0x10000000
OP_NO_TLSv1_2 = 0x08000000
OP_NO_TLSv1_3 = 0x20000000
OP_CIPHER_SERVER_PREFERENCE = 0x400000
OP_SINGLE_DH_USE = 0x0
OP_SINGLE_ECDH_USE = 0x0
OP_NO_COMPRESSION = 0x20000
OP_NO_TICKET = 0x4000
OP_ENABLE_MIDDLEBOX_COMPAT = 0x100000
OP_IGNORE_UNEXPECTED_EOF = 0x80
OP_LEGACY_SERVER_CONNECT = 0x4
OP_NO_RENEGOTIATION = 0x40000000

CERT_NONE = 0
CERT_OPTIONAL = 1
CERT_REQUIRED = 2

VERIFY_DEFAULT = 0
VERIFY_CRL_CHECK_LEAF = 0x4
VERIFY_CRL_CHECK_CHAIN = 0x4 | 0x8
VERIFY_X509_STRICT = 0x20
VERIFY_ALLOW_PROXY_CERTS = 0x40
VERIFY_X509_TRUSTED_FIRST = 0x8000
VERIFY_X509_PARTIAL_CHAIN = 0x80000

HOSTFLAG_ALWAYS_CHECK_SUBJECT = 0x1
HOSTFLAG_NO_WILDCARDS = 0x2
HOSTFLAG_NO_PARTIAL_WILDCARDS = 0x4
HOSTFLAG_MULTI_LABEL_WILDCARDS = 0x8
HOSTFLAG_SINGLE_LABEL_SUBDOMAINS = 0x10
HOSTFLAG_NEVER_CHECK_SUBJECT = 0x20

ENCODING_PEM = 1
ENCODING_DER = 2

SSL_ERROR_SSL = 1
SSL_ERROR_WANT_READ = 2
SSL_ERROR_WANT_WRITE = 3
SSL_ERROR_WANT_X509_LOOKUP = 4
SSL_ERROR_SYSCALL = 5
SSL_ERROR_ZERO_RETURN = 6
SSL_ERROR_WANT_CONNECT = 7
SSL_ERROR_EOF = 8
SSL_ERROR_INVALID_ERROR_CODE = 10

_ALERTS = {
    "CLOSE_NOTIFY": 0, "UNEXPECTED_MESSAGE": 10, "BAD_RECORD_MAC": 20,
    "RECORD_OVERFLOW": 22, "DECOMPRESSION_FAILURE": 30, "HANDSHAKE_FAILURE": 40,
    "BAD_CERTIFICATE": 42, "UNSUPPORTED_CERTIFICATE": 43,
    "CERTIFICATE_REVOKED": 44, "CERTIFICATE_EXPIRED": 45,
    "CERTIFICATE_UNKNOWN": 46, "ILLEGAL_PARAMETER": 47, "UNKNOWN_CA": 48,
    "ACCESS_DENIED": 49, "DECODE_ERROR": 50, "DECRYPT_ERROR": 51,
    "PROTOCOL_VERSION": 70, "INSUFFICIENT_SECURITY": 71, "INTERNAL_ERROR": 80,
    "USER_CANCELLED": 90, "NO_RENEGOTIATION": 100, "UNSUPPORTED_EXTENSION": 110,
    "CERTIFICATE_UNOBTAINABLE": 111, "UNRECOGNIZED_NAME": 112,
    "BAD_CERTIFICATE_STATUS_RESPONSE": 113, "BAD_CERTIFICATE_HASH_VALUE": 114,
    "UNKNOWN_PSK_IDENTITY": 115,
}
for _n, _v in _ALERTS.items():
    globals()["ALERT_DESCRIPTION_" + _n] = _v
del _n, _v

# --- objects ----------------------------------------------------------------


def _unsupported(*_a, **_k):
    raise SSLError("TLS is not available in-guest; use wasi:http (the host terminates TLS)")


def _slot(name):
    """A data descriptor like the C type's getset: ssl.SSLContext reaches these via super()."""
    def get(self):
        return self.__dict__["_" + name]

    def set(self, value):
        self.__dict__["_" + name] = value

    return property(get, set)


class _SSLContext:
    """Accepts configuration, refuses to create connections."""

    options = _slot("options")
    verify_mode = _slot("verify_mode")
    verify_flags = _slot("verify_flags")
    check_hostname = _slot("check_hostname")
    minimum_version = _slot("minimum_version")
    maximum_version = _slot("maximum_version")
    post_handshake_auth = _slot("post_handshake_auth")
    keylog_filename = _slot("keylog_filename")
    num_tickets = _slot("num_tickets")
    security_level = _slot("security_level")
    sni_callback = _slot("sni_callback")
    _host_flags = _slot("host_flags")
    _msg_callback = _slot("msg_callback")
    _psk_client_callback = _slot("psk_client_callback")
    _psk_server_callback = _slot("psk_server_callback")

    def __new__(cls, protocol=PROTOCOL_TLS, *args, **kwargs):
        self = object.__new__(cls)
        d = self.__dict__
        d.update(
            _protocol=protocol,
            _options=OP_ALL | OP_NO_SSLv3,
            _verify_mode=CERT_NONE if protocol == PROTOCOL_TLS_SERVER else CERT_REQUIRED,
            _verify_flags=VERIFY_X509_TRUSTED_FIRST,
            _check_hostname=protocol == PROTOCOL_TLS_CLIENT,
            _host_flags=0,
            _minimum_version=PROTO_TLSv1_2,
            _maximum_version=PROTO_MAXIMUM_SUPPORTED,
            _post_handshake_auth=False,
            _keylog_filename=None,
            _num_tickets=2,
            _security_level=2,
            _sni_callback=None,
            _msg_callback=None,
            _psk_client_callback=None,
            _psk_server_callback=None,
        )
        return self

    @property
    def protocol(self):
        return self._protocol

    def load_verify_locations(self, *a, **k):
        pass

    def load_cert_chain(self, *a, **k):
        pass

    def load_dh_params(self, *a, **k):
        pass

    def set_default_verify_paths(self):
        pass

    def set_ciphers(self, *a):
        pass

    def get_ciphers(self):
        return []

    def set_ecdh_curve(self, *a):
        pass

    def set_alpn_protocols(self, *a):
        pass

    def set_npn_protocols(self, *a):
        pass

    def set_servername_callback(self, cb):
        self.sni_callback = cb

    def session_stats(self):
        return {}

    def cert_store_stats(self):
        return {"x509": 0, "crl": 0, "x509_ca": 0}

    def get_ca_certs(self, binary_form=False):
        return []

    def _wrap_socket(self, *a, **k):
        _unsupported()

    def _wrap_bio(self, *a, **k):
        _unsupported()


class MemoryBIO:
    def __init__(self):
        self._buf = bytearray()
        self.eof = False

    @property
    def pending(self):
        return len(self._buf)

    def read(self, n=-1):
        if n < 0 or n > len(self._buf):
            n = len(self._buf)
        out = bytes(self._buf[:n])
        del self._buf[:n]
        return out

    def write(self, data):
        self._buf += data
        return len(data)

    def write_eof(self):
        self.eof = True


class SSLSession:
    pass


class Certificate:
    pass


def RAND_status():
    return 1


def RAND_add(*_a):
    pass


def RAND_bytes(n):
    import os
    return os.urandom(n)


_OIDS = {
    "1.3.6.1.5.5.7.3.1": (129, "serverAuth", "TLS Web Server Authentication"),
    "1.3.6.1.5.5.7.3.2": (130, "clientAuth", "TLS Web Client Authentication"),
}


def txt2obj(txt, name=False):
    # (nid, shortname, longname, oid); enough for ssl.Purpose at import time.
    for oid, (nid, short, long_) in _OIDS.items():
        if txt in (oid, short, long_):
            return (nid, short, long_, oid)
    raise ValueError(f"unknown object name {txt!r}")


def nid2obj(nid):
    for oid, (n, short, long_) in _OIDS.items():
        if n == nid:
            return (n, short, long_, oid)
    raise ValueError(f"unknown NID {nid}")


class _Paths(tuple):
    pass


def get_default_verify_paths():
    return ("SSL_CERT_FILE", "", "SSL_CERT_DIR", "")


def get_sigalgs():
    return []
HAS_PSK_TLS13 = False

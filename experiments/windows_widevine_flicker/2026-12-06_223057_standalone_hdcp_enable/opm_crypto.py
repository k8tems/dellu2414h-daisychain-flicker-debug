"""Windows certificate validation, RSA-OAEP, and AES-CMAC for the OPM probe."""

import ctypes as C
from ctypes import wintypes as W
from datetime import date
from hashlib import sha256


PTR = C.c_void_p
OUT_PTR = C.POINTER(PTR)
DWORD = W.DWORD
STATUS = C.c_int32
CERT_QUERY_OBJECT_BLOB = 2
CERT_QUERY_CONTENT_FLAG_PKCS7_SIGNED = 1 << 8
CERT_QUERY_FORMAT_FLAG_BINARY = 2
CERT_CHAIN_LOCAL_ONLY = 0x104  # Cache-only retrieval, no root auto-update.
CERT_CHAIN_POLICY_BASE = 1
CERT_CHAIN_POLICY_BASIC_CONSTRAINTS = 5
CERT_STORE_PROV_MEMORY = 2
CERT_STORE_ADD_ALWAYS = 4
CERT_FIND_EXT_ONLY_ENHKEY_USAGE_FLAG = 2
END_ENTITY = 0x40000000
X509_ASN_ENCODING = 1
BCRYPT_PAD_OAEP = 4
# SHA-256 of the DER RSA public key embedded in Microsoft Windows ci.dll.
OPM_ROOT_KEY_SHA256 = "d397f5c155034953909f29d840856abf83563eed9cba6e0b6f7f8541a020556d"
OPM_DRIVER_EKU = b"1.3.6.1.4.1.311.10.5.8"
# This date falls within the validity period of the captured NVIDIA OPM chain.
# It applies only to this process-local chain check.
OPM_CERTIFICATE_DATE = date(2007, 1, 1)


class Blob(C.Structure):
    _fields_ = [("size", DWORD), ("data", PTR)]


class AlgorithmIdentifier(C.Structure):
    _fields_ = [("oid", C.c_char_p), ("parameters", Blob)]


class BitBlob(C.Structure):
    _fields_ = [("size", DWORD), ("data", PTR), ("unused_bits", DWORD)]


class PublicKeyInfo(C.Structure):
    _fields_ = [("algorithm", AlgorithmIdentifier), ("public_key", BitBlob)]


class CertInfoPrefix(C.Structure):
    _fields_ = [
        ("version", DWORD), ("serial", Blob), ("signature", AlgorithmIdentifier),
        ("issuer", Blob), ("start", W.FILETIME), ("end", W.FILETIME),
        ("subject", Blob), ("public_key_info", PublicKeyInfo),
    ]


class CertContext(C.Structure):
    _fields_ = [
        ("encoding", DWORD), ("encoded", PTR), ("encoded_size", DWORD),
        ("info", C.POINTER(CertInfoPrefix)), ("store", PTR),
    ]


class UsageMatch(C.Structure):
    _fields_ = [("match_type", DWORD), ("number_of_oids", DWORD), ("oids", PTR)]


class EnhancedKeyUsage(C.Structure):
    _fields_ = [("count", DWORD), ("oids", C.POINTER(C.c_char_p))]


class ChainParameters(C.Structure):
    # The original CERT_CHAIN_PARA layout precedes the optional extra fields.
    _fields_ = [("size", DWORD), ("requested_usage", UsageMatch)]


class ChainEngineConfig(C.Structure):
    _fields_ = [
        ("size", DWORD), ("restricted_root", PTR), ("restricted_trust", PTR),
        ("restricted_other", PTR), ("number_of_stores", DWORD), ("stores", PTR),
        ("flags", DWORD), ("url_timeout", DWORD), ("maximum_certificates", DWORD),
        ("cycle_detection_modulus", DWORD), ("exclusive_root", PTR),
        ("exclusive_trusted_people", PTR), ("exclusive_flags", DWORD),
    ]


class PolicyParameters(C.Structure):
    _fields_ = [("size", DWORD), ("flags", DWORD), ("extra", PTR)]


class PolicyStatus(C.Structure):
    _fields_ = [
        ("size", DWORD), ("error", DWORD), ("chain_index", W.LONG),
        ("element_index", W.LONG), ("extra", PTR),
    ]


class OaepPadding(C.Structure):
    _fields_ = [("algorithm", W.LPCWSTR), ("label", PTR), ("label_size", DWORD)]


def bind(dll, name, result, *arguments):
    function = getattr(dll, name)
    function.restype = result
    function.argtypes = arguments
    return function


def check_status(name, status):
    if status < 0:
        raise RuntimeError(f"{name}: NTSTATUS 0x{status & 0xFFFFFFFF:08X}")


def encrypt_handshake(certificate_chain, handshake):
    """Validate the PKCS#7 certificate chain and encrypt with its leaf key."""
    crypt = C.WinDLL("crypt32", use_last_error=True)
    bcrypt = C.WinDLL("bcrypt")
    context_type = C.POINTER(CertContext)
    query = bind(crypt, "CryptQueryObject", W.BOOL, DWORD, C.POINTER(Blob),
                 DWORD, DWORD, DWORD, PTR, PTR, PTR, OUT_PTR, OUT_PTR, PTR)
    enum_certs = bind(crypt, "CertEnumCertificatesInStore", context_type, PTR, context_type)
    free_cert = bind(crypt, "CertFreeCertificateContext", W.BOOL, context_type)
    close_store = bind(crypt, "CertCloseStore", W.BOOL, PTR, DWORD)
    close_message = bind(crypt, "CryptMsgClose", W.BOOL, PTR)
    open_store = bind(crypt, "CertOpenStore", PTR, PTR, DWORD, PTR, DWORD, PTR)
    add_cert = bind(crypt, "CertAddCertificateContextToStore", W.BOOL, PTR,
                    context_type, DWORD, PTR)
    create_engine = bind(crypt, "CertCreateCertificateChainEngine", W.BOOL,
                         C.POINTER(ChainEngineConfig), OUT_PTR)
    free_engine = bind(crypt, "CertFreeCertificateChainEngine", None, PTR)
    get_chain = bind(crypt, "CertGetCertificateChain", W.BOOL, PTR, context_type,
                     PTR, PTR, C.POINTER(ChainParameters), DWORD, PTR, OUT_PTR)
    free_chain = bind(crypt, "CertFreeCertificateChain", None, PTR)
    verify = bind(crypt, "CertVerifyCertificateChainPolicy", W.BOOL, PTR, PTR,
                  C.POINTER(PolicyParameters), C.POINTER(PolicyStatus))
    get_eku = bind(crypt, "CertGetEnhancedKeyUsage", W.BOOL, context_type,
                   DWORD, PTR, C.POINTER(DWORD))
    import_key = bind(crypt, "CryptImportPublicKeyInfoEx2", W.BOOL, DWORD,
                      C.POINTER(PublicKeyInfo), DWORD, PTR, OUT_PTR)
    destroy_key = bind(bcrypt, "BCryptDestroyKey", STATUS, PTR)
    encrypt = bind(bcrypt, "BCryptEncrypt", STATUS, PTR, PTR, DWORD,
                   C.POINTER(OaepPadding), PTR, DWORD, PTR, DWORD,
                   C.POINTER(DWORD), DWORD)

    data = C.create_string_buffer(certificate_chain)
    blob = Blob(len(certificate_chain), C.addressof(data))
    store, message = PTR(), PTR()
    if not query(CERT_QUERY_OBJECT_BLOB, C.byref(blob),
                 CERT_QUERY_CONTENT_FLAG_PKCS7_SIGNED, CERT_QUERY_FORMAT_FLAG_BINARY,
                 0, None, None, None, C.byref(store), C.byref(message), None):
        raise C.WinError(C.get_last_error())

    cert = None
    root_store = None
    engine = PTR()
    policy_errors = []
    try:
        while cert := enum_certs(store, cert):
            public_key = cert.contents.info.contents.public_key_info.public_key
            if sha256(C.string_at(public_key.data, public_key.size)).hexdigest() == OPM_ROOT_KEY_SHA256:
                break
        if not cert:
            raise RuntimeError("Driver chain does not contain the pinned Microsoft OPM root key")

        root_store = open_store(CERT_STORE_PROV_MEMORY, 0, None, 0, None)
        if not root_store or not add_cert(root_store, cert, CERT_STORE_ADD_ALWAYS, None):
            raise C.WinError(C.get_last_error())
        free_cert(cert)
        cert = None
        config = ChainEngineConfig(C.sizeof(ChainEngineConfig), exclusive_root=root_store)
        if not create_engine(C.byref(config), C.byref(engine)):
            raise C.WinError(C.get_last_error())

        ticks = (OPM_CERTIFICATE_DATE - date(1601, 1, 1)).days * 86400 * 10_000_000
        validation_time = W.FILETIME(ticks & 0xFFFFFFFF, ticks >> 32)
        params = ChainParameters(C.sizeof(ChainParameters))
        while cert := enum_certs(store, cert):
            chain = PTR()
            if not get_chain(engine, cert, C.byref(validation_time), store, C.byref(params),
                             CERT_CHAIN_LOCAL_ONLY, None, C.byref(chain)):
                raise C.WinError(C.get_last_error())
            try:
                for policy, flags in (
                    (CERT_CHAIN_POLICY_BASIC_CONSTRAINTS, END_ENTITY),
                    (CERT_CHAIN_POLICY_BASE, 0),
                ):
                    options = PolicyParameters(C.sizeof(PolicyParameters), flags)
                    result = PolicyStatus(C.sizeof(PolicyStatus))
                    if not verify(policy, chain, C.byref(options), C.byref(result)):
                        raise C.WinError(C.get_last_error())
                    if result.error:
                        policy_errors.append(f"{policy}:0x{result.error:08X}")
                        break
                else:
                    # Check the OPM EKU on the driver leaf. The pinned legacy
                    # root uses a different set of EKUs than its driver leaves.
                    eku_size = DWORD()
                    if not get_eku(cert, CERT_FIND_EXT_ONLY_ENHKEY_USAGE_FLAG,
                                   None, C.byref(eku_size)):
                        policy_errors.append("no leaf EKU")
                        continue
                    eku_buffer = C.create_string_buffer(eku_size.value)
                    if not get_eku(cert, CERT_FIND_EXT_ONLY_ENHKEY_USAGE_FLAG,
                                   eku_buffer, C.byref(eku_size)):
                        raise C.WinError(C.get_last_error())
                    eku = EnhancedKeyUsage.from_buffer(eku_buffer)
                    if not eku.count or OPM_DRIVER_EKU not in eku.oids[:eku.count]:
                        policy_errors.append("wrong leaf EKU")
                        continue

                    key = PTR()
                    public_info = cert.contents.info.contents.public_key_info
                    if not import_key(X509_ASN_ENCODING, C.byref(public_info),
                                      0, None, C.byref(key)):
                        raise C.WinError(C.get_last_error())
                    try:
                        padding = OaepPadding("SHA512")
                        encrypted = C.create_string_buffer(256)
                        size = DWORD()
                        check_status("BCryptEncrypt (RSA-OAEP)", encrypt(
                            key, handshake, len(handshake), C.byref(padding), None, 0,
                            encrypted, len(encrypted), C.byref(size), BCRYPT_PAD_OAEP
                        ))
                        if size.value != len(encrypted):
                            raise RuntimeError("OPM requires a 2048-bit RSA public key")
                        return encrypted.raw
                    finally:
                        destroy_key(key)
            finally:
                free_chain(chain)
        raise RuntimeError(f"No trusted Microsoft OPM leaf certificate ({', '.join(policy_errors)})")
    finally:
        if cert:
            free_cert(cert)
        if engine:
            free_engine(engine)
        if root_store:
            close_store(root_store, 0)
        if message:
            close_message(message)
        close_store(store, 0)


def omac(key, data):
    """Compute OMAC-1 using the Windows AES-CMAC provider."""
    bcrypt = C.WinDLL("bcrypt")
    open_algorithm = bind(bcrypt, "BCryptOpenAlgorithmProvider", STATUS,
                          OUT_PTR, W.LPCWSTR, W.LPCWSTR, DWORD)
    close_algorithm = bind(bcrypt, "BCryptCloseAlgorithmProvider", STATUS, PTR, DWORD)
    hash_data = bind(bcrypt, "BCryptHash", STATUS, PTR, PTR, DWORD, PTR, DWORD, PTR, DWORD)
    algorithm = PTR()
    check_status("BCryptOpenAlgorithmProvider (AES-CMAC)",
                 open_algorithm(C.byref(algorithm), "AES-CMAC", None, 0))
    try:
        tag = C.create_string_buffer(16)
        check_status("BCryptHash (AES-CMAC)", hash_data(
            algorithm, key, len(key), data, len(data), tag, len(tag)
        ))
        return tag.raw
    finally:
        close_algorithm(algorithm, 0)

"""Signatures of labels."""

import typing as t

from atproto_core.cbor import encode_dag
from atproto_core.did_doc import DidDocument
from atproto_crypto.did import get_did_key
from atproto_crypto.verify import verify_signature

if t.TYPE_CHECKING:
    from atproto_client import models
    from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurvePrivateKey

LABEL_VERSION: t.Final = 1
LABEL_KEY_ID: t.Final = '#atproto_label'


def _encode(label: 'models.ComAtprotoLabelDefs.Label') -> bytes:
    """Encode what a signature covers. Fields without a value are left out."""
    fields = {
        'ver': LABEL_VERSION,
        'src': label.src,
        'uri': label.uri,
        'cid': label.cid,
        'val': label.val,
        'neg': label.neg or None,
        'cts': label.cts,
        'exp': label.exp,
    }
    return encode_dag({name: value for name, value in fields.items() if value is not None})


def sign_label(
    label: 'models.ComAtprotoLabelDefs.Label', private_key: 'EllipticCurvePrivateKey'
) -> 'models.ComAtprotoLabelDefs.Label':
    """Sign a label.

    Args:
        label: Label to sign. It is not changed.
        private_key: P-256 or secp256k1 private key of the labeler.

    Returns:
        :obj:`models.ComAtprotoLabelDefs.Label`: The label with its version and signature.
    """
    # imported on use: `cryptography` is slow to import, and verification may not need it
    from atproto_crypto.algs import get_private_key_algorithm

    signature = get_private_key_algorithm(private_key).sign(private_key, _encode(label))
    update = {'ver': LABEL_VERSION, 'neg': label.neg or None, 'sig': signature}
    return label.model_copy(update=update)


def verify_label(label: 'models.ComAtprotoLabelDefs.Label', key: t.Union[str, DidDocument]) -> bool:
    """Check the signature of a label.

    It does not tell whether the label still applies: see its ``exp`` and ``neg``.

    Args:
        label: Label to check.
        key: DID document of ``label.src``, or its key ``#atproto_label`` as a ``did:key``.

    Returns:
        :obj:`bool`: Whether the signature is valid. It is not for a label of an unknown version, without a signature
            or by another DID than that of the document.

    Raises:
        :class:`atproto.exceptions.DidKeyError`: The key is malformed.
    """
    if label.ver != LABEL_VERSION or label.sig is None:
        return False

    did_key = _get_label_key(key, label.src) if isinstance(key, DidDocument) else key
    return did_key is not None and verify_signature(did_key, _encode(label), label.sig)


def _get_label_key(document: DidDocument, did: str) -> t.Optional[str]:
    if document.id != did:
        return None

    for method in document.verification_method or ():
        if method.id in {LABEL_KEY_ID, f'{did}{LABEL_KEY_ID}'} and method.public_key_multibase:
            return get_did_key(method.type, method.public_key_multibase)

    return None

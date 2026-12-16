"""SIGN THE APPROVED-BINDING RECORD. THE APPROVER'S TOOL.

THE APPROVED-BINDING RECORD IS THE ARTEFACT THAT NAMES THE APPROVED PROTOCOL
REVISION AND THE APPROVED IMPLEMENTATION REVISION. **IT MUST NOT APPROVE
ITSELF.** THIS SCRIPT ADDS THE APPROVER'S SIGNATURE TO IT.

THE SIGNATURE IS AN Ed25519 SIGNATURE OVER THE RECORD'S APPROVAL FIELDS, MADE
WITH A PRIVATE KEY **HELD OUTSIDE THE REPOSITORY**. THE TRUSTED PUBLIC KEY IS
PROVISIONED OUTSIDE THE REPOSITORY TOO, AND THE GATE REFUSES IF IT IS ABSENT.

**THIS SCRIPT RUNS NO WORKLOAD, CONSUMES NO NEXT-1 UNIT AND GRANTS NOTHING.**

USAGE
-----
    python scripts/sir_next1_capacity_sign_approved_binding.py \
        --record docs/SIR_NEXT1_CAPACITY_APPROVED_BINDING.json \
        --private-key <path outside the repository>

THE PRIVATE KEY IS READ FROM THE PATH GIVEN AND IS NEVER WRITTEN, COPIED INTO
THE REPOSITORY, OR PRINTED.
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path

SIR = Path(__file__).resolve().parent.parent
if str(SIR / "scripts") not in sys.path:
    sys.path.insert(0, str(SIR / "scripts"))

import sir_next1_capacity_authority as gate  # noqa: E402


def main(argv=None) -> int:
    the_parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    the_parser.add_argument(
        "--record", default=str(SIR / gate.THE_APPROVED_BINDING_RELATIVE_PATH))
    the_parser.add_argument(
        "--private-key", required=True,
        help="the Ed25519 private key PEM. IT MUST LIVE OUTSIDE THE REPOSITORY.")
    the_parser.add_argument(
        "--public-key-out",
        help="write the corresponding public key PEM here, for provisioning "
             "outside the repository.")
    the_args = the_parser.parse_args(argv)

    the_record_path = Path(the_args.record)
    the_private_path = Path(the_args.private_key)

    # **THE LOCATION CHECK COMES FIRST, BEFORE THE KEY IS READ OR PROCESSED.**
    # IN C6 THE ORDER WAS EXISTS -> READ -> LOAD -> DERIVE -> LOCATION CHECK,
    # SO THE UTILITY READ AND PROCESSED THE PRIVATE KEY BEFORE ENFORCING THE
    # CONSTRAINT. **THE KEY MUST NOT BE TOUCHED UNTIL ITS LOCATION IS
    # ESTABLISHED.**
    #
    # **THIS CALLS THE GATE MODULE's OWN CHECK**, SO THERE IS **ONE**
    # IMPLEMENTATION OF THE RULE AND THE TWO CANNOT DRIFT. IT **FAILS CLOSED**:
    # IF THE LOCATION CANNOT BE ESTABLISHED, THE ANSWER IS "INSIDE" AND THE
    # KEY IS REFUSED.
    the_inside, the_inside_reason = gate.the_path_is_inside_repository(
        the_private_path, {"repository": SIR})
    if the_inside:
        the_resolved_private, the_resolve_error = \
            gate.the_resolved_location(the_private_path)
        the_where = (str(the_resolved_private) if the_resolved_private is not None
                     else f"an UNRESOLVED location ({the_resolve_error})")
        print(f"REFUSED: the private key {the_private_path} RESOLVES TO "
              f"{the_where}, which is {the_inside_reason}. THE APPROVER's "
              f"PRIVATE KEY MUST LIVE OUTSIDE THE REPOSITORY: A KEY INSIDE IT "
              f"COULD BE REPLACED ALONGSIDE THE RECORD IT IS SUPPOSED TO "
              f"ANCHOR, AND THE TRUSTED PUBLIC KEY IS REFUSED WHEN IT RESOLVES "
              f"INSIDE THE REPOSITORY. **THE KEY WAS NOT READ.**")
        return 2

    # **THE PUBLIC KEY MUST NOT BE WRITTEN INSIDE THE REPOSITORY EITHER.**
    # THE TRUSTED PUBLIC KEY IS REFUSED THERE BY THE GATE, SO WRITING IT
    # THERE PRODUCES A KEY THAT CANNOT BE USED AND MISLEADS THE OPERATOR.
    if the_args.public_key_out:
        the_public_out = Path(the_args.public_key_out)
        the_out_inside, the_out_reason = gate.the_path_is_inside_repository(
            the_public_out, {"repository": SIR})
        if the_out_inside:
            print(f"REFUSED: the public key output destination {the_public_out} "
                  f"is {the_out_reason}. THE TRUSTED PUBLIC KEY MUST BE "
                  f"PROVISIONED OUTSIDE THE REPOSITORY: THE GATE REFUSES A KEY "
                  f"THAT RESOLVES INSIDE IT, SO WRITING IT THERE WOULD "
                  f"PRODUCE A KEY THAT CANNOT BE USED.")
            return 2

    if not the_private_path.exists():
        print(f"REFUSED: the private key {the_private_path} does not exist")
        return 2
    try:
        the_private_pem = the_private_path.read_bytes()
    except Exception as the_error:
        print(f"REFUSED: the private key could not be read: {the_error!r}")
        return 2

    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import (
            Ed25519PrivateKey)
        from cryptography.hazmat.primitives.serialization import (
            load_pem_private_key, load_pem_public_key,
            Encoding, PublicFormat, PrivateFormat, NoEncryption)
    except Exception as the_error:
        print(f"REFUSED: the Ed25519 library is unavailable: {the_error!r}")
        return 2

    try:
        the_private_key = load_pem_private_key(the_private_pem, password=None)
    except Exception as the_error:
        print(f"REFUSED: the private key could not be loaded: {the_error!r}")
        return 2
    if not isinstance(the_private_key, Ed25519PrivateKey):
        print("REFUSED: the private key is not an Ed25519 private key")
        return 2

    the_public_pem = the_private_key.public_key().public_bytes(
        Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)

    if not the_record_path.exists():
        print(f"REFUSED: the approved binding record {the_record_path} "
              f"does not exist")
        return 2
    the_payload = json.loads(the_record_path.read_text(encoding="utf-8"))

    # THE FINGERPRINT IS OF THE KEY's DER `SubjectPublicKeyInfo`**, THE
    # CANONICAL FORM OF THE KEY, SO IT DOES NOT DEPEND ON THE PEM WRAPPING.
    the_fingerprint, the_fingerprint_error = gate.the_public_key_fingerprint(
        the_public_pem)
    if not the_fingerprint:
        print(f"REFUSED: the public key's fingerprint could not be computed: "
              f"{the_fingerprint_error}")
        return 2
    the_payload["the_approval_key_fingerprint"] = the_fingerprint
    # THE SIGNATURE COVERS THE FINGERPRINT, SO THE FINGERPRINT CANNOT BE
    # SWAPPED WITHOUT INVALIDATING THE SIGNATURE.
    the_payload["the_approval_signature"] = base64.b64encode(
        the_private_key.sign(
            gate.the_approved_binding_signed_bytes(the_payload))
    ).decode("ascii")

    # THE VERIFIER MUST ACCEPT WHAT IS WRITTEN. VERIFY BEFORE WRITING.
    the_ok, the_error = gate.the_verify_approved_binding_signature(
        the_payload, the_public_pem)
    if not the_ok:
        print(f"REFUSED: the signature does not verify against its own public "
              f"key: {the_error}")
        return 2

    # WRITE WITH NEWLINE="\n" SO THE COMMITTED BLOB AND THE WORKING TREE ARE
    # THE SAME BYTES. A DIGEST QUOTED FROM THE WORKING TREE MUST BE A COMMIT'S
    # ARTEFACT, NOT A CRLF VARIANT OF IT.
    the_text = json.dumps(the_payload, indent=1, sort_keys=True) + "\n"
    with open(the_record_path, "w", encoding="utf-8", newline="\n") as the_file:
        the_file.write(the_text)

    if the_args.public_key_out:
        the_public_out = Path(the_args.public_key_out)
        with open(the_public_out, "wb") as the_file:
            the_file.write(the_public_pem)

    print(f"the approved binding record {the_record_path} is signed")
    print(f"  the trusted public key fingerprint is {the_fingerprint}")
    print(f"  (SHA-256 over the key's DER SubjectPublicKeyInfo encoding)")
    print(f"  provision the public key OUTSIDE the repository, e.g. at "
          f"$SIR_NEXT1_APPROVED_BINDING_PUBLIC_KEY")
    print("  the private key was read from "
          f"{the_private_path} and was NOT written into the repository")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

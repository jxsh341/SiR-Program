"""NON-WORKLOAD regression tests for the C7 capacity-characterisation corrections.

**NOTHING IN THIS FILE RUNS THE REAL ALS-Icarus WORKLOAD.**

C7 closes the THREE gaps the independent C6 review left open:

1. **RESOLVED-PATH FAILURES FAILED OPEN.** C6 resolved the trusted key's path
   and the repository roots with a `try: resolve() except: absolute()`
   fallback. An absolute path does not follow a junction or a symlink, so the
   containment comparison it fed **could not establish** whether the path
   resolved inside the repository. Substituting it and continuing is failing
   open. **RESOLUTION FAILURE IS NOW AN EXPLICIT REFUSAL**, for the candidate
   AND for every repository root.

2. **THE SIGNING UTILITY READ THE PRIVATE KEY BEFORE CHECKING ITS LOCATION.**
   The C6 order was exists -> read -> load -> derive -> location check, so
   the private key was read and processed before the constraint was enforced.
   **THE LOCATION CHECK NOW COMES FIRST**, and it fails closed. The
   `--public-key-out` destination is also refused when it resolves inside the
   repository.

3. **THE JUNCTION TEST COULD SKIP.** C6 called `pytest.skip()` when a
   junction could not be created, so the suite could report success without
   exercising the required security case. **IT NOW FAILS.**

The C6 tests are preserved. The C6 summary's claim that the junction test
"fails loudly if a junction cannot be made rather than passing vacuously" was
**WRONG** -- it skipped. That claim is corrected here and in the C7 summary.
"""
import ast
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import sir_next1_capacity_authority as gate  # noqa: E402
import sir_next1_real_capacity_characterisation as harness  # noqa: E402


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _an_approver_keypair(tmp_path):
    """AN Ed25519 KEYPAIR. THE PRIVATE HALF STAYS IN THE TEMPORARY DIRECTORY."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey)
    from cryptography.hazmat.primitives.serialization import (
        Encoding, PublicFormat, PrivateFormat, NoEncryption)

    the_key = Ed25519PrivateKey.generate()
    the_private = the_key.private_bytes(
        Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    the_public = the_key.public_key().public_bytes(
        Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    the_private_path = Path(tmp_path) / "the_private_key.pem"
    the_public_path = Path(tmp_path) / "the_public_key.pem"
    the_private_path.write_bytes(the_private)
    the_public_path.write_bytes(the_public)
    return the_key, the_private_path, the_public_path, the_public


def _a_signed_record(the_key, **fields):
    """A BINDING RECORD WITH A VALID APPROVER SIGNATURE AND FINGERPRINT."""
    from cryptography.hazmat.primitives.serialization import (
        Encoding, PublicFormat)
    the_der = the_key.public_key().public_bytes(
        Encoding.DER, PublicFormat.SubjectPublicKeyInfo)
    the_payload = {
        "the_schema": "sir-next1-capacity-approved-binding-v1",
        "the_approved_protocol_revision": "0" * 40,
        "the_approved_protocol_digest": "1" * 64,
        "the_approved_implementation_revision": "2" * 40,
        "the_approval_key_fingerprint": hashlib.sha256(the_der).hexdigest(),
    }
    the_payload.update(fields)
    the_payload["the_approval_signature"] = base64.b64encode(
        the_key.sign(gate.the_approved_binding_signed_bytes(the_payload))
    ).decode("ascii")
    return the_payload


def _a_junction_into_the_repository(tmp_path, the_name="the_junction"):
    """A WINDOWS DIRECTORY JUNCTION POINTING **INTO** THE REPOSITORY.

    **THIS FAILS IF THE JUNCTION CANNOT BE MADE. IT NEVER SKIPS.** A MISSING
    JUNCTION IS A MISSING VERIFICATION OF A REQUIRED SECURITY CASE, AND A
    SUITE THAT COUNTS IT AS A PASS REPORTS SUCCESS IT DID NOT ESTABLISH.
    """
    the_root = Path(tmp_path)
    the_junction = the_root / the_name
    if the_junction.exists():
        return the_junction
    the_bat = the_root / "the_mklink.bat"
    the_bat.write_text(
        "@echo off\r\n"
        f'mklink /J "{the_junction}" "{ROOT}"\r\n',
        encoding="utf-8", newline="")
    the_result = subprocess.run(
        ["cmd.exe", "/c", str(the_bat)],
        capture_output=True, text=True, timeout=120)
    if not the_junction.exists():
        pytest.fail(

            "A DIRECTORY JUNCTION COULD NOT BE CREATED, SO THE REQUIRED "
            "SECURITY CASE -- A TRUSTED KEY PATH THAT RESOLVES INTO THE "
            "REPOSITORY THROUGH A JUNCTION -- WAS **NOT VERIFIED**. THIS "
            "TEST FAILS RATHER THAN SKIPS. "
            f"mklink output: {the_result.stdout} {the_result.stderr}")
    return the_junction




class _the_resolution_broken:
    """MAKES `Path.resolve()` FAIL, TO PROVE THE BOUNDARY FAILS CLOSED.

    THE FALLBACK THAT C6 USED -- `except: absolute()` -- WOULD HAVE SWALLOWED
    THIS FAILURE AND CONTINUED. **THE FAILURE MUST SURFACE AS A REFUSAL.**
    """

    def __init__(self, the_target):
        self.the_target = str(the_target)
        self.the_original = None

    def __enter__(self):
        self.the_original = Path.resolve
        the_original = self.the_original
        the_target = self.the_target

        def the_broken_resolve(self_path, *args, **kwargs):
            if the_target in str(self_path):
                raise OSError("the resolution was forced to fail for the test")
            return the_original(self_path, *args, **kwargs)

        Path.resolve = the_broken_resolve
        return self

    def __exit__(self, *_exc):
        Path.resolve = self.the_original
        return False


# ==========================================================================
# 1. RESOLUTION FAILURE MUST FAIL CLOSED
# ==========================================================================
def test_an_unresolvable_trusted_key_is_refused(tmp_path):
    """**THE C6 DEFECT.** IF THE TRUSTED KEY's LOCATION CANNOT BE ESTABLISHED,
    THE GATE MUST REFUSE. IT MUST NOT FALL BACK TO AN ABSOLUTE PATH AND
    CONTINUE."""
    _the_key, _the_private, the_public_path, _the_public = \
        _an_approver_keypair(tmp_path)
    the_paths = {"approved_binding_public_key": the_public_path,
                 "repository": tmp_path / "the_repository"}
    with _the_resolution_broken(the_public_path):
        the_read, the_error = gate.the_trusted_approver_public_key(the_paths)
    assert the_read is None
    assert "COULD NOT BE RESOLVED" in the_error
    # THE REFUSAL MUST SAY THE BOUNDARY COULD NOT BE ESTABLISHED.
    assert "cannot be established" in the_error or \
        "location cannot be established" in the_error


def test_an_unresolvable_repository_root_is_refused(tmp_path):
    """**THE OTHER SIDE OF THE BOUNDARY.** IF THE REPOSITORY ROOT's LOCATION
    CANNOT BE ESTABLISHED, THE GATE MUST REFUSE. THE BOUNDARY CANNOT BE
    PROVEN ABSENT WHEN IT CANNOT BE ESTABLISHED AT ALL."""
    _the_key, _the_private, the_public_path, _the_public = \
        _an_approver_keypair(tmp_path)
    the_repository = tmp_path / "the_repository"
    the_repository.mkdir()
    the_paths = {"approved_binding_public_key": the_public_path,
                 "repository": the_repository}
    with _the_resolution_broken(the_repository):
        the_read, the_error = gate.the_trusted_approver_public_key(the_paths)
    assert the_read is None
    assert "could not be resolved" in the_error


def test_the_location_check_answers_inside_when_it_cannot_establish(tmp_path):
    """THE LOCATION CHECK ITSELF ANSWERS "INSIDE" -- A REFUSAL -- WHEN THE
    LOCATION CANNOT BE ESTABLISHED."""
    the_paths = {"repository": tmp_path / "the_repository"}
    with _the_resolution_broken(tmp_path / "the_repository"):
        the_inside, the_reason = gate.the_path_is_inside_repository(
            tmp_path / "the_key.pem", the_paths)
    assert the_inside is True
    assert "could not be resolved" in the_reason


def test_the_resolution_helper_refuses_rather_than_falling_back(tmp_path):
    """THE HELPER ITSELF: RESOLUTION FAILURE RETURNS `None` AND AN ERROR. IT
    NEVER RETURNS AN ABSOLUTE PATH."""
    with _the_resolution_broken(tmp_path / "the_key.pem"):
        the_resolved, the_error = gate.the_resolved_location(
            tmp_path / "the_key.pem")
    assert the_resolved is None
    assert "could not be resolved" in the_error


def test_the_resolution_helper_still_resolves_a_good_path(tmp_path):
    """THE CONTROL: THE HELPER RESOLVES A PATH THAT CAN BE RESOLVED."""
    the_resolved, the_error = gate.the_resolved_location(tmp_path)
    assert the_error == ""
    assert the_resolved is not None
    assert the_resolved == Path(tmp_path).resolve()


# ==========================================================================
# 2. THE SIGNING UTILITY CHECKS THE LOCATION BEFORE IT READS THE KEY
# ==========================================================================
def _the_signer():
    import sir_next1_capacity_sign_approved_binding as signer
    return signer


def test_the_signer_refuses_an_in_repository_private_key_without_reading_it(
        tmp_path, capsys):
    """**THE C6 DEFECT.** THE PRIVATE KEY MUST NOT BE READ OR PROCESSED
    BEFORE ITS LOCATION IS ENFORCED.

    THE PROOF: THE KEY IS PLACED INSIDE THE REPOSITORY AND ITS CONTENT IS
    **GARBAGE**, SO ANY READING OR LOADING OF IT WOULD PRODUCE A DIFFERENT
    ERROR. THE REFUSAL MUST BE THE **LOCATION** REFUSAL, AND IT MUST SAY THE
    KEY WAS NOT READ.
    """
    the_signer = _the_signer()
    _the_key, _the_private, _the_public_path, _the_public = \
        _an_approver_keypair(tmp_path)
    the_private = ROOT / "the_private_key_for_the_c7_test.pem"
    the_record = tmp_path / "the_binding.json"
    the_record.write_text(json.dumps({
        "the_approved_protocol_revision": "0" * 40,
        "the_approved_protocol_digest": "1" * 64,
        "the_approved_implementation_revision": "2" * 40,
    }), encoding="utf-8")
    try:
        # **GARBAGE**: IF THE KEY WERE READ AND LOADED, THE ERROR WOULD BE
        # "could not be loaded", NOT THE LOCATION REFUSAL.
        the_private.write_bytes(b"NOT A PRIVATE KEY AT ALL")
        the_code = the_signer.main([
            "--record", str(the_record),
            "--private-key", str(the_private)])
        the_printed = capsys.readouterr().out
        assert the_code == 2
        assert "INSIDE the repository" in the_printed
        # **THE KEY WAS NOT READ.** THE REFUSAL SAYS SO.
        assert "THE KEY WAS NOT READ" in the_printed
        # AND IT IS NOT A LOADING FAILURE.
        assert "could not be loaded" not in the_printed
    finally:
        if the_private.exists():
            the_private.unlink()
    assert not the_private.exists()


def test_the_signer_refuses_an_unresolvable_private_key(tmp_path, capsys):
    """THE SIGNING UTILITY FAILS CLOSED TOO: IF THE LOCATION CANNOT BE
    ESTABLISHED, THE KEY IS REFUSED WITHOUT BEING READ."""
    the_signer = _the_signer()
    _the_key, the_private_path, _the_public_path, _the_public = \
        _an_approver_keypair(tmp_path)
    the_record = tmp_path / "the_binding.json"
    the_record.write_text(json.dumps({
        "the_approved_protocol_revision": "0" * 40,
        "the_approved_protocol_digest": "1" * 64,
        "the_approved_implementation_revision": "2" * 40,
    }), encoding="utf-8")
    with _the_resolution_broken(the_private_path):
        the_code = the_signer.main([
            "--record", str(the_record),
            "--private-key", str(the_private_path)])
    the_printed = capsys.readouterr().out
    assert the_code == 2
    assert "UNRESOLVED location" in the_printed or \
        "could not be resolved" in the_printed
    assert "THE KEY WAS NOT READ" in the_printed


def test_the_signer_refuses_an_in_repository_public_key_output(
        tmp_path, capsys):
    """**`--public-key-out` MUST NOT WRITE A TRUST ANCHOR INSIDE THE
    REPOSITORY.** THE GATE REFUSES A KEY THERE, SO WRITING IT THERE PRODUCES
    A KEY THAT CANNOT BE USED AND MISLEADS THE OPERATOR."""
    the_signer = _the_signer()
    _the_key, the_private_path, _the_public_path, _the_public = \
        _an_approver_keypair(tmp_path)
    the_record = tmp_path / "the_binding.json"
    the_record.write_text(json.dumps({
        "the_approved_protocol_revision": "0" * 40,
        "the_approved_protocol_digest": "1" * 64,
        "the_approved_implementation_revision": "2" * 40,
    }), encoding="utf-8")
    the_public_out = ROOT / "the_public_key_for_the_c7_test.pem"
    try:
        the_code = the_signer.main([
            "--record", str(the_record),
            "--private-key", str(the_private_path),
            "--public-key-out", str(the_public_out)])
        the_printed = capsys.readouterr().out
        assert the_code == 2
        assert "public key output destination" in the_printed
        # **NOTHING WAS WRITTEN.**
        assert not the_public_out.exists()
    finally:
        if the_public_out.exists():
            the_public_out.unlink()
    assert not the_public_out.exists()


def test_the_signer_accepts_an_outside_public_key_output(tmp_path, capsys):
    """THE CONTROL: A PUBLIC KEY OUTPUT OUTSIDE THE REPOSITORY IS WRITTEN."""
    the_signer = _the_signer()
    _the_key, the_private_path, _the_public_path, _the_public = \
        _an_approver_keypair(tmp_path)
    the_record = tmp_path / "the_binding.json"
    the_record.write_text(json.dumps({
        "the_approved_protocol_revision": "0" * 40,
        "the_approved_protocol_digest": "1" * 64,
        "the_approved_implementation_revision": "2" * 40,
    }), encoding="utf-8")
    the_public_out = Path(tmp_path) / "the_written_public_key.pem"
    the_code = the_signer.main([
        "--record", str(the_record),
        "--private-key", str(the_private_path),
        "--public-key-out", str(the_public_out)])
    assert the_code == 0
    assert the_public_out.exists()


def test_the_signer_still_works_for_a_legitimate_key(tmp_path):
    """THE CONTROL: THE SIGNING UTILITY STILL WORKS."""
    the_signer = _the_signer()
    _the_key, the_private_path, _the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    the_record = tmp_path / "the_binding.json"
    the_record.write_text(json.dumps({
        "the_approved_protocol_revision": "0" * 40,
        "the_approved_protocol_digest": "1" * 64,
        "the_approved_implementation_revision": "2" * 40,
    }), encoding="utf-8")
    the_code = the_signer.main([
        "--record", str(the_record),
        "--private-key", str(the_private_path)])
    assert the_code == 0
    the_payload = json.loads(the_record.read_text(encoding="utf-8"))
    assert the_payload.get("the_approval_signature")
    the_fingerprint, the_error = gate.the_public_key_fingerprint(the_public)
    assert the_error == ""
    assert the_payload["the_approval_key_fingerprint"] == the_fingerprint


# ==========================================================================
# 3. THE JUNCTION CASE IS MANDATORY, NOT SKIPPABLE
# ==========================================================================
def test_the_junction_case_is_mandatory_and_was_exercised(tmp_path):
    """**THE C6 DEFECT.** THE JUNCTION CASE MUST BE EXERCISED, AND THE TEST
    MUST NOT SKIP.

    THIS TEST FAILS IF A JUNCTION CANNOT BE MADE, AND IT **ALSO ASSERTS THAT
    THE JUNCTION WAS REALLY CREATED AND REALLY RESOLVES INTO THE
    REPOSITORY** -- SO A JUNCTION THAT WAS CREATED BUT DOES NOT ACTUALLY
    RESOLVE INSIDE CANNOT PASS EITHER.
    """
    the_junction = _a_junction_into_the_repository(tmp_path)
    assert the_junction.exists()
    the_probe = the_junction / "docs" / "SIR_NEXT1_CAPACITY_APPROVED_BINDING.json"
    assert the_probe.exists()
    the_resolved = the_probe.resolve()
    # **THE JUNCTION MUST REALLY RESOLVE INTO THE REPOSITORY.**
    assert ROOT.resolve() in the_resolved.parents


def test_the_junction_case_refuses_the_trusted_key(tmp_path):
    """THE JUNCTION CASE ITSELF: A TRUSTED KEY PATH THAT RESOLVES INTO THE
    REPOSITORY THROUGH A JUNCTION IS REFUSED."""
    the_junction = _a_junction_into_the_repository(tmp_path, "the_junction2")
    the_key = the_junction / "docs" / "SIR_NEXT1_CAPACITY_APPROVED_BINDING.json"
    the_paths = {"approved_binding_public_key": the_key,
                 "repository": tmp_path / "the_repository"}
    the_read, the_error = gate.the_trusted_approver_public_key(the_paths)
    assert the_read is None
    assert "INSIDE the repository" in the_error


_THE_HELPER_NAME = "_a_junction_into_the_repository"


def _the_top_level_helper_definitions(the_source):
    """**EVERY TOP-LEVEL DEFINITION** OF THE JUNCTION HELPER, FOUND BY AST.

    **TEXTUAL SEARCH IS NOT ENOUGH.** A TEXTUAL EXTRACTOR THAT TAKES THE
    FIRST MATCH IS DEFEATED BY A SAFE FIRST DEFINITION FOLLOWED BY A SKIPPING
    SECOND ONE: **PYTHON BINDS THE LAST DEFINITION**, SO THE TEXTUAL GUARD
    INSPECTS THE ONE THAT IS NEVER CALLED AND THE REAL ONE SKIPS.
    """
    the_tree = ast.parse(the_source)
    return [the_node for the_node in the_tree.body
            if isinstance(the_node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and the_node.name == _THE_HELPER_NAME]


_THE_NOT_CONSTANT = object()

# `ast.TryStar` EXISTS ONLY ON NEWER PYTHONS, SO THE TUPLE IS BUILT HERE.
_THE_TRY_NODES = (ast.Try,) + ((ast.TryStar,)
                               if hasattr(ast, "TryStar") else ())


def _the_constant_value(the_node):
    """THE VALUE OF AN EXPRESSION BUILT ONLY FROM CONSTANTS, OR
    `_THE_NOT_CONSTANT` WHEN IT DEPENDS ON RUNTIME STATE.

    `if False:` IS A CONSTANT-FALSE CONDITION: ITS BODY **CAN NEVER
    EXECUTE**. `if tmp_path.exists():` IS NOT A CONSTANT -- IT DEPENDS ON
    THE FILESYSTEM, SO THE BRANCH MIGHT RUN.

    ONLY CONSTANT-FOLDED EXPRESSIONS COUNT. A NAME OR A CALL IS RUNTIME
    STATE, SO IT IS `_THE_NOT_CONSTANT`.
    """
    if isinstance(the_node, ast.Constant):
        return the_node.value
    if isinstance(the_node, ast.UnaryOp):
        if isinstance(the_node.op, ast.Not):
            the_inner = _the_constant_value(the_node.operand)
            if the_inner is _THE_NOT_CONSTANT:
                return _THE_NOT_CONSTANT
            return not the_inner
        if isinstance(the_node.op, (ast.UAdd, ast.USub)):
            the_inner = _the_constant_value(the_node.operand)
            if (the_inner is _THE_NOT_CONSTANT
                    or not isinstance(the_inner, (int, float))):
                return _THE_NOT_CONSTANT
            return (+the_inner if isinstance(the_node.op, ast.UAdd)
                    else -the_inner)
        return _THE_NOT_CONSTANT
    if isinstance(the_node, ast.BoolOp):
        the_is_and = isinstance(the_node.op, ast.And)
        for the_operand in the_node.values:
            the_folded = _the_constant_value(the_operand)
            if the_folded is _THE_NOT_CONSTANT:
                return _THE_NOT_CONSTANT
            if the_is_and and not the_folded:
                # SHORT-CIRCUITS: THE REST OF THE OPERANDS IS IRRELEVANT.
                return False
            if not the_is_and and the_folded:
                return True
        return the_is_and
    if isinstance(the_node, ast.Compare) and len(the_node.ops) == 1:
        the_left = _the_constant_value(the_node.left)
        if the_left is _THE_NOT_CONSTANT:
            return _THE_NOT_CONSTANT
        the_right = _the_constant_value(the_node.comparators[0])
        if the_right is _THE_NOT_CONSTANT:
            return _THE_NOT_CONSTANT
        the_op = the_node.ops[0]
        try:
            if isinstance(the_op, ast.Eq):
                return the_left == the_right
            if isinstance(the_op, ast.NotEq):
                return the_left != the_right
            if isinstance(the_op, ast.Is):
                return the_left is the_right
            if isinstance(the_op, ast.IsNot):
                return the_left is not the_right
            if isinstance(the_op, ast.In):
                return the_left in the_right
            if isinstance(the_op, ast.NotIn):
                return the_left not in the_right
            if isinstance(the_op, ast.Lt):
                return the_left < the_right
            if isinstance(the_op, ast.LtE):
                return the_left <= the_right
            if isinstance(the_op, ast.Gt):
                return the_left > the_right
            if isinstance(the_op, ast.GtE):
                return the_left >= the_right
        except TypeError:
            return _THE_NOT_CONSTANT
        return _THE_NOT_CONSTANT
    if isinstance(the_node, ast.IfExp):
        the_test = _the_constant_value(the_node.test)
        if the_test is _THE_NOT_CONSTANT:
            return _THE_NOT_CONSTANT
        return _the_constant_value(
            the_node.body if the_test else the_node.orelse)
    try:
        return ast.literal_eval(the_node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return _THE_NOT_CONSTANT


def _the_unreachable_nodes(the_node):
    """THE NODES THAT **CAN NEVER EXECUTE**.

    A BRANCH WHOSE CONDITION IS A CONSTANT THAT IS ALWAYS FALSE NEVER RUNS,
    AND SO NEITHER DOES ANYTHING INSIDE IT. NEITHER DOES ANY STATEMENT
    AFTER A `return`, `raise`, `continue` OR `break` IN THE SAME BLOCK.

    **A `pytest.fail` IN DEAD CODE IS NOT A CALL THE HELPER MAKES.** THE
    REQUIRED SECURITY CASE WOULD BE REPORTED AS A PASSING VERIFICATION IT
    DID NOT ESTABLISH.
    """
    the_dead = set()

    def the_kill(the_statements):
        for the_statement in the_statements:
            for the_inner in ast.walk(the_statement):
                the_dead.add(id(the_inner))

    def the_block(the_statements, the_reachable):
        """WALKS A BLOCK. RETURNS WHETHER IT CAN COMPLETE NORMALLY."""
        the_live = the_reachable
        for the_statement in the_statements:
            if not the_live:
                the_kill([the_statement])
                continue
            if isinstance(the_statement, ast.If):
                the_test = _the_constant_value(the_statement.test)
                if the_test is _THE_NOT_CONSTANT:
                    the_body_live, the_else_live = True, True
                else:
                    the_body_live = bool(the_test)
                    the_else_live = not the_test
                the_block(the_statement.body, the_body_live)
                the_block(the_statement.orelse, the_else_live)
            elif isinstance(the_statement, ast.While):
                the_test = _the_constant_value(the_statement.test)
                the_body_live = ((the_test is _THE_NOT_CONSTANT)
                                 or bool(the_test))
                the_block(the_statement.body, the_body_live)
            elif isinstance(the_statement, (ast.For, ast.AsyncFor)):
                the_iter = _the_constant_value(the_statement.iter)
                the_body_live = not (
                    the_iter is not _THE_NOT_CONSTANT
                    and hasattr(the_iter, "__len__") and len(the_iter) == 0)
                the_block(the_statement.body, the_body_live)
            elif isinstance(the_statement, _THE_TRY_NODES):
                the_body_live = the_block(the_statement.body, True)
                for the_handler in the_statement.handlers:
                    the_block(the_handler.body, True)
                # THE `else` RUNS ONLY IF THE `try` COMPLETED NORMALLY.
                the_block(the_statement.orelse, the_body_live)
                the_block(the_statement.finalbody, True)
            elif isinstance(the_statement, (ast.With, ast.AsyncWith)):
                the_block(the_statement.body, True)
            elif isinstance(the_statement, ast.Match):
                for the_case in the_statement.cases:
                    the_block(the_case.body, True)
            if isinstance(the_statement, (ast.Return, ast.Raise,
                                          ast.Continue, ast.Break)):
                the_live = False
        return the_live

    the_block(the_node.body, True)
    return the_dead


def _the_helper_body_nodes(the_node):
    """**THE HELPER's OWN EXECUTABLE BODY**, EXCLUDING NESTED SCOPES AND
    STATICALLY UNREACHABLE CODE.

    **`ast.walk` DESCENDS INTO NESTED FUNCTION, ASYNC-FUNCTION, CLASS AND
    LAMBDA DEFINITIONS.** A `pytest.fail` INSIDE ANY OF THEM IS **NOT A CALL
    THE HELPER MAKES**: THE NESTED CODE IS NEVER CALLED, SO THE REQUIRED
    SECURITY CASE WOULD BE REPORTED AS A PASSING VERIFICATION IT DID NOT
    ESTABLISH.

    **A LAMBDA IS DEFERRED EXECUTION.** A `lambda:` IS AN EXPRESSION THAT
    PRODUCES A FUNCTION OBJECT; ITS BODY RUNS ONLY WHEN THAT OBJECT IS
    CALLED. A HELPER THAT **ASSIGNS** A LAMBDA AND NEVER CALLS IT MAKES NO
    `pytest.fail` CALL AT ALL.

    **DEAD CODE IS NOT EXECUTED CODE.** A `pytest.fail` UNDER A BRANCH
    WHOSE CONDITION IS A CONSTANT THAT IS ALWAYS FALSE (`if False:`) IS
    PRESENT IN THE SOURCE BUT NEVER RUNS. **SYNTAX IS NOT BEHAVIOUR.**

    THIS YIELDS THE NODES OF THE HELPER's OWN, REACHABLE BODY ONLY.
    """
    the_dead = _the_unreachable_nodes(the_node)
    the_kept = []
    for the_statement in the_node.body:
        for the_inner in ast.walk(the_statement):
            if isinstance(the_inner, (ast.FunctionDef, ast.AsyncFunctionDef,
                                      ast.ClassDef, ast.Lambda)):
                # A NESTED SCOPE IS NOT THE HELPER's OWN BODY. EVERY NODE
                # INSIDE IT IS EXCLUDED, INCLUDING ITS OWN NESTED NODES.
                continue
            the_kept.append(the_inner)
    # EXCLUDE EVERYTHING THAT LIVES INSIDE A NESTED SCOPE.
    the_excluded = set()
    for the_statement in the_node.body:
        for the_inner in ast.walk(the_statement):
            if isinstance(the_inner, (ast.FunctionDef, ast.AsyncFunctionDef,
                                      ast.ClassDef, ast.Lambda)):
                for the_deep in ast.walk(the_inner):
                    the_excluded.add(id(the_deep))
    return [the_inner for the_inner in the_kept
            if id(the_inner) not in the_excluded
            and id(the_inner) not in the_dead]


def _the_helper_calls(the_node):
    """THE NAMES OF THE `pytest.<NAME>` CALLS **THE HELPER ITSELF MAKES**,
    TAKEN FROM ITS OWN EXECUTABLE BODY -- NOT FROM THE RAW TEXT, AND NOT
    FROM NESTED SCOPES.

    A TEXTUAL SEARCH FOR "pytest.skip" ALSO MATCHES THE WORD INSIDE A
    COMMENT OR A DOCSTRING, WHICH IS NOT A CALL. THE AST SEES THE CALLS --
    BUT **ONLY THE ONES THE HELPER ACTUALLY EXECUTES**.
    """
    the_called = set()
    for the_inner in _the_helper_body_nodes(the_node):
        if not isinstance(the_inner, ast.Call):
            continue
        the_func = the_inner.func
        if (isinstance(the_func, ast.Attribute)
                and isinstance(the_func.value, ast.Name)
                and the_func.value.id == "pytest"):
            the_called.add(the_func.attr)
    return the_called


def _the_helper_cannot_skip(the_source):
    """**THE GUARD ITSELF, AS A FUNCTION**, SO THAT A TEST CAN PROVE THE GUARD
    IS ABLE TO FAIL.

    IT REQUIRES, **BY AST**:

    1. **EXACTLY ONE** TOP-LEVEL DEFINITION OF THE HELPER IN THE MODULE --
       SO A SAFE FIRST DEFINITION FOLLOWED BY A SKIPPING SECOND ONE IS
       REJECTED RATHER THAN PASSED;
    2. THAT SINGLE DEFINITION **CALLS `pytest.fail`**; AND
    3. THAT SINGLE DEFINITION **DOES NOT CALL `pytest.skip`**.

    **IT INSPECTS THE FUNCTION PYTHON ACTUALLY BINDS.** WITH EXACTLY ONE
    TOP-LEVEL DEFINITION, THAT IS THE ONE; THE COUNT IS WHAT MAKES THE
    BINDING UNAMBIGUOUS.
    """
    the_defs = _the_top_level_helper_definitions(the_source)
    assert len(the_defs) == 1, (
        f"the junction helper must have EXACTLY ONE top-level definition, "
        f"and {len(the_defs)} were found. Python binds the LAST one, so a "
        f"safe first definition followed by a skipping second definition "
        f"would defeat a guard that only reads the first.")
    the_called = _the_helper_calls(the_defs[0])
    assert "skip" not in the_called, (
        "the junction helper can SKIP, so a missing junction would be "
        "reported as a passing verification it did not establish")
    assert "fail" in the_called, (
        "the junction helper does not fail loudly, so a missing junction "
        "would not be reported at all")
    return the_defs[0]


def test_no_test_in_the_suite_skips(tmp_path):
    """**THE EVIDENCE-QUALITY RULE.** A SKIPPED SECURITY TEST IS NOT A PASSED
    ONE. THIS ASSERTS THAT THE JUNCTION HELPER **CANNOT SKIP**: IT CALLS
    `pytest.fail`, NOT `pytest.skip`.

    **TWO LIVE HELPERS, TWO GUARDS.** THE C7 JUNCTION TESTS CALL THE HELPER
    DEFINED IN **THIS MODULE**, SO THIS MODULE's OWN SOURCE IS WHAT MUST BE
    READ -- READING THE C6 FILE PROVES NOTHING ABOUT THE HELPER THESE TESTS
    ACTUALLY RELY ON, AND IT IS EXACTLY THAT MISTAKE THAT C8 CORRECTED. THE
    C6 SUITE HAS ITS OWN HELPER, WHICH IS ALSO LIVE, SO IT IS GUARDED TOO.
    """
    # 1. **THIS MODULE's** HELPER -- THE ONE THE C7 JUNCTION TESTS CALL.
    the_source = Path(__file__).read_text(encoding="utf-8")
    _the_helper_cannot_skip(the_source)
    # 2. THE C6 SUITE's OWN HELPER -- ALSO LIVE, AND PREVIOUSLY THE ONLY
    #    ONE GUARDED. ITS COVERAGE MUST NOT REGRESS.
    the_c6 = ROOT / "tests" / "test_sir_next1_capacity_c6_authority.py"
    _the_helper_cannot_skip(the_c6.read_text(encoding="utf-8"))


def test_the_skip_guard_would_catch_a_reintroduced_skip(tmp_path):
    """**THE GUARD MUST BE ABLE TO FAIL.** A GUARD THAT CANNOT DETECT THE
    DEFECT IT EXISTS TO DETECT ESTABLISHES NOTHING.

    THIS FEEDS THE GUARD A **SYNTHETIC** HELPER THAT SKIPS -- INDEPENDENT OF
    HOW THIS FILE HAPPENS TO LOOK RIGHT NOW -- AND REQUIRES THE GUARD TO
    **REJECT** IT. THE SYNTHETIC SOURCE IS USED DELIBERATELY: A MUTATION OF
    THE LIVE FILE COULD FAIL TO APPLY (AND SO PROVE NOTHING) IF THE LIVE
    HELPER HAD ALREADY BEEN CHANGED BACK TO SKIPPING.
    """
    the_synthetic = (
        "def _a_junction_into_the_repository(tmp_path):\n"
        "    if not tmp_path.exists():\n"
        "        pytest.skip('a junction could not be created')\n"
        "\n"
        "\n"
        "def _a_something_else():\n"
        "    pass\n")
    with pytest.raises(AssertionError):
        _the_helper_cannot_skip(the_synthetic)


def test_the_skip_guard_would_catch_a_reintroduced_skip_in_this_file(tmp_path):
    """**THE SAME PROOF, AGAINST THIS FILE's OWN SOURCE.** THE GUARD IS RUN
    ON A COPY OF THIS MODULE IN WHICH THE HELPER's `pytest.fail` HAS BEEN
    REPLACED BY `pytest.skip`, AND THE GUARD MUST REJECT THAT COPY.

    THIS IS THE REGRESSION CHECK FOR THE C7 DEFECT: **IF THE C7 HELPER WERE
    CHANGED BACK TO SKIPPING, THIS TEST FAILS.**
    """
    the_source = Path(__file__).read_text(encoding="utf-8")
    # THE SINGLE DEFINITION, BY AST -- AND ITS EXACT SOURCE.
    the_defs = _the_top_level_helper_definitions(the_source)
    assert len(the_defs) == 1, (
        "this module must have exactly one top-level helper definition")
    the_helper = ast.get_source_segment(the_source, the_defs[0])
    assert the_helper is not None
    # REINTRODUCE THE SKIP **IN THE HELPER**, HOWEVER IT IS CURRENTLY
    # WRITTEN.
    the_broken_helper, the_count = re.subn(
        r"pytest\.fail\(", "pytest.skip(", the_helper, count=1)
    if the_count == 0:
        # THE HELPER NEITHER FAILS NOR SKIPS: MAKE THE SKIP EXPLICIT.
        the_broken_helper = the_helper + "\n    pytest.skip('reintroduced')\n"
    assert "pytest.skip" in the_broken_helper, (
        "the broken copy was not actually broken, so this test proves nothing")
    the_broken_source = the_source.replace(the_helper, the_broken_helper, 1)
    assert the_broken_source != the_source, (
        "the broken copy was not actually broken, so this test proves nothing")
    with pytest.raises(AssertionError):
        _the_helper_cannot_skip(the_broken_source)


def test_the_skip_guard_would_catch_a_duplicate_definition(tmp_path):
    """**THE C9 BYPASS, EXECUTED AGAINST THE GUARD.**

    A TEXTUAL EXTRACTOR THAT TAKES THE FIRST MATCH IS DEFEATED BY A **SAFE
    FIRST DEFINITION FOLLOWED BY A SKIPPING SECOND ONE**: **PYTHON BINDS THE
    LAST DEFINITION**, SO THE TEXTUAL GUARD INSPECTS THE ONE THAT IS NEVER
    CALLED, AND THE REAL HELPER SKIPS.

    THIS PROVES THE AST GUARD REJECTS THAT SOURCE. **THE BYPASS WAS
    REPRODUCED AGAINST THE C8 GUARD BEFORE THIS CORRECTION -- IT PASSED.**
    """
    the_synthetic = (
        "def _a_junction_into_the_repository(tmp_path):\n"
        "    if not tmp_path.exists():\n"
        "        pytest.fail('safe first definition')\n"
        "\n"
        "\n"
        "def _a_junction_into_the_repository(tmp_path):\n"
        "    if not tmp_path.exists():\n"
        "        pytest.skip('second definition -- Python binds THIS one')\n")
    with pytest.raises(AssertionError):
        _the_helper_cannot_skip(the_synthetic)


def test_the_skip_guard_would_catch_a_nested_scope_fail(tmp_path):
    """**THE C10 BYPASS, EXECUTED AGAINST THE GUARD.**

    `ast.walk` DESCENDS INTO NESTED FUNCTION DEFINITIONS. A `pytest.fail`
    INSIDE A NESTED `def` IS **NOT A CALL THE HELPER MAKES**: THE NESTED
    FUNCTION IS NEVER CALLED, SO THE REQUIRED SECURITY CASE WOULD BE
    REPORTED AS A PASSING VERIFICATION IT DID NOT ESTABLISH.

    THIS PROVES THE GUARD REJECTS THAT SOURCE. **THE BYPASS WAS REPRODUCED
    AGAINST THE C9 GUARD BEFORE THIS CORRECTION -- IT PASSED.**
    """
    # THE REVIEWER's SYNTHETIC HELPER, VERBATIM IN SUBSTANCE.
    the_synthetic = (
        "def _a_junction_into_the_repository(tmp_path):\n"
        "    def unused():\n"
        "        pytest.fail('This call is never reached')\n"
        "    return tmp_path\n")
    with pytest.raises(AssertionError):
        _the_helper_cannot_skip(the_synthetic)


def test_the_skip_guard_would_catch_a_nested_scope_skip(tmp_path):
    """**THE SAME NESTED-SCOPE BYPASS, WITH A SKIP INSTEAD OF A FAIL.**

    A NESTED `pytest.skip` IS ALSO NOT A CALL THE HELPER MAKES, AND IT MUST
    NOT COUNT AS A SKIP EITHER -- THE HELPER MUST HAVE NO `pytest.skip` IN
    ITS OWN BODY, AND A NESTED ONE DOES NOT SATISFY OR VIOLATE THAT RULE.
    THE HELPER IN THIS SYNTHETIC SOURCE HAS NEITHER, SO IT MUST BE REJECTED
    FOR THE MISSING DIRECT FAIL.
    """
    the_synthetic = (
        "def _a_junction_into_the_repository(tmp_path):\n"
        "    def unused():\n"
        "        pytest.skip('This call is never reached')\n"
        "    return tmp_path\n")
    with pytest.raises(AssertionError):
        _the_helper_cannot_skip(the_synthetic)


def test_the_skip_guard_would_catch_a_lambda_scope_fail(tmp_path):
    """**THE C11 BYPASS, EXECUTED AGAINST THE GUARD.**

    **A LAMBDA IS DEFERRED EXECUTION.** A `lambda:` IS AN EXPRESSION THAT
    PRODUCES A FUNCTION OBJECT; ITS BODY RUNS ONLY WHEN THAT OBJECT IS
    CALLED. A HELPER THAT **ASSIGNS** A LAMBDA AND NEVER CALLS IT MAKES NO
    `pytest.fail` CALL AT ALL.

    `ast.walk` DESCENDS INTO THE LAMBDA'S BODY, SO WITHOUT THE EXCLUSION
    THE GUARD FINDS THE `pytest.fail` AND ACCEPTS A HELPER THAT NEITHER
    FAILS NOR SKIPS.

    THIS PROVES THE GUARD REJECTS THAT SOURCE. **THE BYPASS WAS REPRODUCED
    AGAINST THE SHIPPED C10 GUARD BEFORE THIS CORRECTION -- IT PASSED.**
    """
    # THE REVIEWER's SYNTHETIC HELPER, VERBATIM.
    the_synthetic = (
        "def _a_junction_into_the_repository(tmp_path):\n"
        "    unused = lambda: pytest.fail('This call is never reached')\n"
        "    return tmp_path\n")
    with pytest.raises(AssertionError):
        _the_helper_cannot_skip(the_synthetic)


def test_the_skip_guard_would_catch_a_lambda_scope_skip(tmp_path):
    """**THE SAME LAMBDA BYPASS, WITH A SKIP INSTEAD OF A FAIL.**

    A LAMBDA'S `pytest.skip` IS ALSO NOT A CALL THE HELPER MAKES. THE
    HELPER IN THIS SYNTHETIC SOURCE HAS NEITHER, SO IT MUST BE REJECTED FOR
    THE MISSING DIRECT FAIL.
    """
    the_synthetic = (
        "def _a_junction_into_the_repository(tmp_path):\n"
        "    unused = lambda: pytest.skip('This call is never reached')\n"
        "    return tmp_path\n")
    with pytest.raises(AssertionError):
        _the_helper_cannot_skip(the_synthetic)


def test_the_skip_guard_would_catch_an_unreachable_fail(tmp_path):
    """**THE C12 BYPASS, EXECUTED AGAINST THE GUARD.**

    **SYNTAX IS NOT BEHAVIOUR.** A `pytest.fail` UNDER A BRANCH WHOSE
    CONDITION IS A CONSTANT THAT IS ALWAYS FALSE IS **PRESENT IN THE
    SOURCE BUT NEVER EXECUTED**. THE AST SEES A DIRECT CALL, SO A GUARD
    THAT ONLY ESTABLISHES SYNTACTIC PRESENCE ACCEPTS A HELPER THAT
    NEITHER FAILS NOR SKIPS.

    THIS PROVES THE GUARD REJECTS THAT SOURCE. **THE BYPASS WAS REPRODUCED
    AGAINST THE SHIPPED C11 GUARD BEFORE THIS CORRECTION -- IT PASSED.**
    """
    # THE REVIEWER's SYNTHETIC HELPER, VERBATIM.
    the_synthetic = (
        "def _a_junction_into_the_repository(tmp_path):\n"
        "    if False:\n"
        "        pytest.fail('This call is never reached')\n"
        "    return tmp_path\n")
    with pytest.raises(AssertionError):
        _the_helper_cannot_skip(the_synthetic)


def test_the_skip_guard_would_catch_an_unreachable_fail_after_a_return(tmp_path):
    """**THE SAME DEFECT, IN ITS OTHER FORM: DEAD CODE AFTER A RETURN.**

    A STATEMENT AFTER `return` IN THE SAME BLOCK **CAN NEVER EXECUTE**, AND
    THE GUARD MUST NOT COUNT A `pytest.fail` THERE EITHER.
    """
    the_synthetic = (
        "def _a_junction_into_the_repository(tmp_path):\n"
        "    return tmp_path\n"
        "    pytest.fail('This call is never reached')\n")
    with pytest.raises(AssertionError):
        _the_helper_cannot_skip(the_synthetic)


def test_the_skip_guard_would_catch_an_unreachable_fail_in_a_while_false(tmp_path):
    """**AND IN A `while False:` LOOP BODY, WHICH NEVER RUNS EITHER.**"""
    the_synthetic = (
        "def _a_junction_into_the_repository(tmp_path):\n"
        "    while False:\n"
        "        pytest.fail('This call is never reached')\n"
        "    return tmp_path\n")
    with pytest.raises(AssertionError):
        _the_helper_cannot_skip(the_synthetic)


def test_a_direct_fail_in_the_helpers_own_body_is_accepted(tmp_path):
    """**THE POSITIVE CASE.** THE GUARD MUST STILL ACCEPT A HELPER THAT
    CALLS `pytest.fail` **IN ITS OWN BODY**, SO THE RESTRICTION DOES NOT
    REJECT A CORRECT HELPER.
    """
    the_synthetic = (
        "def _a_junction_into_the_repository(tmp_path):\n"
        "    if not tmp_path.exists():\n"
        "        pytest.fail('a junction could not be created')\n"
        "    return tmp_path\n")
    the_node = _the_helper_cannot_skip(the_synthetic)
    assert the_node is not None


def test_the_helper_has_exactly_one_definition_in_each_live_module(tmp_path):
    """**THE LIVE MODULES MUST EACH HAVE EXACTLY ONE** TOP-LEVEL DEFINITION
    OF THE JUNCTION HELPER.

    THIS IS THE CONDITION THAT MAKES THE BINDING UNAMBIGUOUS, AND IT IS
    ASSERTED DIRECTLY RATHER THAN ONLY INDIRECTLY THROUGH THE GUARD.
    """
    for the_module in (Path(__file__),
                       ROOT / "tests" / "test_sir_next1_capacity_c6_authority.py"):
        the_source = the_module.read_text(encoding="utf-8")
        the_defs = _the_top_level_helper_definitions(the_source)
        assert len(the_defs) == 1, (
            f"{the_module.name} has {len(the_defs)} top-level definitions of "
            f"{_THE_HELPER_NAME}; it must have exactly one, because Python "
            f"binds the last and a safe first definition would defeat the "
            f"guard")


def test_the_repository_is_clean_of_key_material():
    """NO KEY MATERIAL MAY BE LEFT IN THE REPOSITORY BY THE TEST SUITE."""
    the_result = subprocess.run(
        ["git", "-C", str(ROOT), "status", "--porcelain"],
        capture_output=True, text=True, timeout=120)
    assert "the_private_key_for_the_c7_test" not in the_result.stdout
    assert "the_public_key_for_the_c7_test" not in the_result.stdout
    for the_pem in ROOT.rglob("*.pem"):
        the_relative = the_pem.relative_to(ROOT)
        assert ".sir" not in str(the_relative), (
            f"a PEM file is inside the repository: {the_relative}")

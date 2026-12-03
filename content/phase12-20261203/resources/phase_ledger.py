"""Read and verify the project lead's phase register. No network or job execution."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal

import attrs
import numpy as np
from jsonschema import Draft202012Validator
from packaging.specifiers import SpecifierSet
from packaging.version import InvalidVersion, Version
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from referencing import Registry

SUPPORTED = SpecifierSet(">=1.0,<2.0")
Name = Annotated[str, Field(min_length=1, max_length=200)]
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Identifier = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9-]{2,100}$")]


class Record(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False,
                              str_strip_whitespace=True)


class Evidence(Record):
    file: Name
    bytes: Annotated[int, Field(ge=0)]
    sha256: Digest


class Change(Record):
    id: Identifier
    change_key: Identifier
    phase: Annotated[int, Field(ge=12, le=16)]
    stage: Literal["x1", "x2", "x3"]
    title: Name
    contributor: Name
    reviewer: Name | None
    decision: Literal["accepted", "proposed", "held"]
    scope: Annotated[str, Field(min_length=10, max_length=1600)]
    evidence: Annotated[list[Evidence], Field(min_length=1, max_length=64)]


class Register(Record):
    schema_version: str
    changes: list[Change]


@attrs.frozen
class Observation:
    bytes: int
    sha256: str


def unique_keys(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f"Repeated JSON key {name}")
        result[name] = value
    return result


def read_json(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_keys,
                      parse_constant=lambda val: reject(f"Invalid JSON number {val}"))


def reject(message):
    raise ValueError(message)


def observe(root, name):
    relative = PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts or "\\" in name or ":" in name:
        raise ValueError(f"Expected a relative evidence path: {name}")
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"Evidence lies outside the project or is not a file: {name}")
    hasher = hashlib.sha256()
    count = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(131072), b""):
            hasher.update(block)
            count += len(block)
    return Observation(count, hasher.hexdigest())


def numeric_vector_equal(left, right):
    """Compare a finite 1-D JSON number vector without float-casting integer inputs."""
    def ratios(vector):
        if not isinstance(vector, (list, tuple, np.ndarray)):
            raise ValueError("Expected a nonempty numeric vector")
        if (isinstance(vector, np.ndarray) and vector.ndim != 1) or not len(vector):
            raise ValueError("Expected a nonempty numeric vector")
        result = []
        for value in vector:
            # NumPy duration scalars also inherit np.integer. Their dtype kind
            # identifies them before conversion could erase their units.
            kind = value.dtype.kind if isinstance(value, np.generic) else None
            if type(value) is int or kind in ("i", "u"):
                result.append((int(value), 1))
            elif type(value) is float or kind == "f":
                if not np.isfinite(value):
                    raise ValueError("Expected a finite number")
                result.append(value.as_integer_ratio())
            else:
                raise ValueError("Expected a JSON number")
        return np.array(result, dtype=object)

    return bool(np.array_equal(ratios(left), ratios(right)))


def verify(raw, root):
    # Only the fixed, locally generated schema is accepted. Its definitions are local.
    schema = Register.model_json_schema()
    validator = Draft202012Validator(schema, registry=Registry())
    issue = next(validator.iter_errors(raw), None)
    if issue:
        raise ValueError(f"Invalid register field at {list(issue.absolute_path)}: {issue.message}")
    register = Register.model_validate(raw)
    if Version(register.schema_version) not in SUPPORTED:
        raise ValueError("Unsupported register version")
    root = root.resolve(strict=True)
    seen_ids, seen_keys, observations = set(), set(), {}
    phases = {phase: {"accepted": 0, "proposed": 0, "held": 0} for phase in range(12, 17)}
    for change in register.changes:
        if change.id in seen_ids or change.change_key in seen_keys:
            raise ValueError(f"Repeated change ID or change key in {change.id}")
        seen_ids.add(change.id)
        seen_keys.add(change.change_key)
        if change.decision == "accepted" and not change.reviewer:
            raise ValueError(f"{change.id} needs its accepting reviewer")
        for pin in change.evidence:
            if pin.file not in observations:
                observations[pin.file] = observe(root, pin.file)
            if observations[pin.file] != Observation(pin.bytes, pin.sha256):
                raise ValueError(f"{change.id} evidence changed at {pin.file}")
        phases[change.phase][change.decision] += 1
    return {"schema_version": register.schema_version, "changes": len(seen_ids),
            "evidence_files": len(observations), "counts_by_phase": phases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("register", type=Path)
    parser.add_argument("--evidence-root", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(read_json(args.register), args.evidence_root), sort_keys=True))
        return 0
    except (ValueError, OSError, InvalidVersion, ValidationError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=True), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

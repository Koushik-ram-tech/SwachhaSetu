"""Split-path guards. Stage 5.5 must not load the frozen test COCO file."""

from __future__ import annotations

from pathlib import Path

TEST_MANIFEST_NAME = "taco1_test.json"
VAL_MANIFEST_NAME = "taco1_val.json"


class SplitGuardError(RuntimeError):
    pass


def ensure_not_test_manifest(path: Path | str, role: str = "validation") -> Path:
    resolved = Path(path)
    if resolved.name == TEST_MANIFEST_NAME:
        raise SplitGuardError(
            f"{role} evaluation must not load {TEST_MANIFEST_NAME} (got {resolved})"
        )
    return resolved


def ensure_test_manifest(path: Path | str) -> Path:
    resolved = Path(path)
    if resolved.name != TEST_MANIFEST_NAME:
        raise SplitGuardError(f"Stage 5.6 must load {TEST_MANIFEST_NAME} (got {resolved})")
    return resolved


def command_line_forbids_test(argv: list[str]) -> None:
    joined = " ".join(argv)
    if TEST_MANIFEST_NAME in joined:
        raise SplitGuardError(f"command line must not name {TEST_MANIFEST_NAME}: {argv}")


def abort_if_cross_split_near_duplicates(
    pairs: list[dict],
    split_of: dict[int, str],
) -> list[dict]:
    """Fail closed when a near-duplicate pair has members in different splits.

    `pairs` is a list of {a, b, ...} image-id records (synthetic or prepare-time
    dHash pairs). This function does not open TACO photographs or the frozen
    test COCO file.
    """
    leaking: list[dict] = []
    for pair in pairs:
        a, b = int(pair["a"]), int(pair["b"])
        sa, sb = split_of.get(a), split_of.get(b)
        if sa and sb and sa != sb:
            leaking.append(
                {
                    "a": a,
                    "b": b,
                    "hamming": pair.get("hamming"),
                    "splits": [sa, sb],
                }
            )
    if leaking:
        raise SplitGuardError(f"cross-split near-duplicates: {leaking}")
    return leaking

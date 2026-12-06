"""Per-image TACO metadata plus Stage 5.3 research-use decision.

Original JSON `license` strings are never overwritten.

Local academic training of the official reviewed set is based on the authors'
Zenodo v1.0 CC BY 4.0 dataset publication (DOI 10.5281/zenodo.3587843), the
paper statement that images are under free copyright licences, and the TACO
site T&C — not on silently filling missing fields with CC BY 4.0.

This does not authorize public redistribution of photographs, public model
deployment, or commercial use.
"""

from __future__ import annotations

RESEARCH_USE_BASIS = (
    "official_taco_reviewed_set; zenodo_v1.0_cc-by-4.0_10.5281/zenodo.3587843; "
    "paper_arxiv_2003.06975_free_copyright_licences; "
    "local_noncommercial_mca_research_only"
)

ORIGINAL_FIELD_NOTES = {
    "missing": "JSON license is null; not rewritten as CC BY 4.0; research use rests on Zenodo/paper/T&C",
    "unspecified_cc": "JSON token is 'CC' without deed; not rewritten; research use rests on Zenodo/paper/T&C",
    "odbl": (
        "JSON records ODbL OpenLitterMap; ODbL s2.4 does not itself license JPEG copyright; "
        "research use of this official TACO file rests on Zenodo CC BY 4.0 compilation plus paper"
    ),
    "other": "JSON identifier kept verbatim",
}


def original_field_note(raw: object) -> str:
    if raw is None or raw == "":
        return ORIGINAL_FIELD_NOTES["missing"]
    text = str(raw).strip()
    if text == "CC":
        return ORIGINAL_FIELD_NOTES["unspecified_cc"]
    if text.startswith("ODBL"):
        return ORIGINAL_FIELD_NOTES["odbl"]
    return ORIGINAL_FIELD_NOTES["other"]


def classify_image_license(raw: object) -> dict:
    identifier = "" if raw is None else str(raw).strip()
    return {
        "license_identifier": identifier,
        "license_description": original_field_note(raw),
        "required_attribution": (
            "TACO: Pedro F. Proença and Pedro Simões, arXiv:2003.06975; "
            "Zenodo 10.5281/zenodo.3587843 (CC BY 4.0). "
            "OpenLitterMap & Contributors where JSON records ODbL."
        ),
        "eligibility": "research_use_local_academic",
        "exclusion_reason": "",
        "research_use_basis": RESEARCH_USE_BASIS,
        "redistribution_of_photos": "not_authorized_from_this_repository",
        "public_model_deployment": "not_authorized",
        "commercial_use": "not_authorized",
    }

from app.config import BLOOD_GROUPS

# Donors who can give red cells to a recipient of the given group.
COMPATIBLE_DONORS: dict[str, list[str]] = {
    "O-": ["O-"],
    "O+": ["O-", "O+"],
    "A-": ["O-", "A-"],
    "A+": ["O-", "O+", "A-", "A+"],
    "B-": ["O-", "B-"],
    "B+": ["O-", "O+", "B-", "B+"],
    "AB-": ["O-", "A-", "B-", "AB-"],
    "AB+": list(BLOOD_GROUPS),
}


def compatible_donor_groups(recipient_group: str | None) -> list[str] | None:
    if not recipient_group:
        return None
    return COMPATIBLE_DONORS.get(recipient_group)


def is_compatible(donor_group: str | None, recipient_group: str | None) -> bool:
    if not donor_group or not recipient_group:
        return False
    return donor_group in COMPATIBLE_DONORS.get(recipient_group, [])

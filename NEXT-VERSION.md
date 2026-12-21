# Pending for the Next Version

Changes agreed for the next CAIEC version (likely CAIEC-0327). Nothing here is in the published text yet. The
behind-the-meter clarifications, the region test, location-based reporting and the regional factors went into
CAIEC-1226 (republished 21 December 2026, C1226-14 to C1226-17).
On release, move each item into `_changelog.qmd` with a change ID (see `VERSIONING.md`) and delete it here.

## Routing for Geography and Global Scopes

CAIEC-1226 (§6.5) keeps the provider factor for usage recorded only by geography or as global, with no average
across regions. Still to decide: whether such usage should take the highest-emitting factor among the regions that
may serve it where that is higher than the provider factor (for example a geography that includes gcp:asia-south1).

## Water (CAIWC)

The regional table's water values follow CAIWC: AWS regional WUE converted from withdrawal at 75% (CAIWC §7), and
CAIWC's regional generation water factors (§4.2) where the zone has one. CAIWC should say so in §3.4 and §4.2.

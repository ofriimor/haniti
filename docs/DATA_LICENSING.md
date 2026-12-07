# Data Licensing

*Not legal advice. Items marked ⚖️ need review by an Israeli lawyer before launch.*

## Tel Aviv-Yafo open data
- Portal terms state data is provided "AS IS" without warranty, and the municipality may change terms without notice [D5].
- The licence text quoted in an OSM community thread requires stating the source and linking to the licence where possible [D7].
- A 2023 municipal procedure (No. 911) governs open-data publication [D6].
- ⚖️ The GIS REST layers (gisn.tel-aviv.gov.il) are not themselves labeled with a licence in their JSON (copyright text is just the layer number). Confirm they fall under the portal licence before production use.
- **Implementation:** every facility from these layers carries `attribution = "מקור: עיריית תל אביב-יפו"` and `licence_url`; the app shows it on the facility card. Data is cached with `fetched_at` and never presented as live if older than the configured TTL.

## OpenStreetMap
- ODbL 1.0: attribution "© OpenStreetMap contributors"; derived *databases* that are publicly used must be shared alike.
- **Implementation:** we store OSM-derived facilities in a separate provider namespace with attribution; we do not merge them into a proprietary DB we redistribute.

## Commercial providers (Quercus, Park Assist, ParkHelp, Parkapp, AFCON)
- No terms available; adapters disabled. ⚖️ Any contract must cover: purpose limitation to the vehicle owner's own retrieval, data retention, Data of Special Sensitivity handling (L2), sub-processor terms, and a prohibition on plate-only lookup by third parties.

## User-generated data
- Photos stay on device by default. Server sync is opt-in. Location history is Data of Special Sensitivity under Amendment 13 (L2) — see PRIVACY.md.

# Progress 2 baseline reconciliation

- Live checkout HEAD `13a0874`; cached `origin/main` also `13a0874`, but GitHub connector verified remote main `560a5d1` (one commit ahead; 0 behind). Fetch failed DNS resolution. The working tree already contained the uncommitted Progress 2 implementation. No remote changes were made.
- Local Downloads complete package: 168 matching entries, no missing entries, 2 changed files (`README.md`, `.gitattributes`).
- Local original report and legacy generator: 28 pages, 2,561,266 bytes; submitted baseline: 36 pages, 2,882,756 bytes. Exact baseline SHA256 `658b86ec72c0e682a31ef2218c07c0dc4ac0faeb27e6aaaa8ba9e83066aa065e`. The newer PDF is preserved verbatim at `docs/evidence/progress2/report_baseline_36p.pdf` and its pages are authoritative for unchanged sections, tables, figures and evidence.
- The old generator is preserved as `tools/build_progress2_report_legacy.py`; the new generator starts from the preserved PDF and applies explicit section-local revisions. `--baseline-only` exports the byte-identical baseline. This avoids re-generating historical measurements from mutable artifacts.
- The attached logo transfer was unavailable; current PNGs are extracted from the submitted PDF, not the exact new supplied images. Replace the two files with the supplied originals when available.

## Follow-up on 20 December 2026

The original logo bytes are now available; both PNG display assets are derived from the exact supplied University images. Fresh real clean (236/236), external hotspot interruption (40/40), and alert recovery (60/60, third-fault activation and fifth-healthy clear) are recorded separately in Appendix H. The 13 December clean summary and exact original replay/schedule source bytes are preserved under `docs/evidence/progress2/` by SHA-256. The old archive captures and metrics remain historical rather than being overwritten.

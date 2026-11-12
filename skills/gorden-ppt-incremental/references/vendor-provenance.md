# Vendor provenance

The user identified `孙敬康` as their own nickname and stated that the creator permits private modification of the two personalized packages. Keep this note as provenance, not as a substitute for any written third-party license required outside the user's private workflow.

Reviewed inputs:

- `wps-jsa-addin-builder__zsyz44jrxfhdyj_孙敬康_专用.zip`
  - Size: `11535502` bytes
  - SHA-256: `4990ad8b7a8e96fc2f0814c3ebcdb4abbde35545945be6e02818f999372054b4`
  - Entries/files: `11719` / `11719`
  - Total uncompressed bytes: `18342082`
  - Maximum entry bytes: `196166`
  - Full per-entry content-manifest SHA-256: `935b71bf69a21b940a4f1be9c1934e206ed436b4a1b082d5efbb96cb7acd5fe9`
- `wpsjs-addin-builder__zsyz44jrxfhdyj_孙敬康_专用.zip`
  - Size: `13328755` bytes
  - SHA-256: `27520b6177ecdf4645bbbcb3eca8e2a023acaf09d3e4077a81d2c06fa1ed7abb`
  - Entries/files: `11766` / `11765`
  - Total uncompressed bytes: `24336642`
  - Maximum entry bytes: `1183239`
  - Full per-entry content-manifest SHA-256: `2f1257dfdf0707d000e8fa1b2c79430c0a6f7bad1194accf070b042e597e9b01`

On 2026-08-12 the controller opened every archive entry as a byte stream and
fed each entry path, size, and SHA-256 into the content-manifest hashes above.
Neither archive was installed or executed. No duplicate names, encrypted
entries, symlinks, or path-traversal entries were found. The WPSJS archive's
Mac offline installer pattern was used only to identify the WPS-owned
`jsaddons/publish.xml` registration boundary. Its installer scripts, fixed-port
HTTP server, clipboard/proxy/filesystem routes, LaunchAgent logic, EXE, and
PowerShell remain excluded.

Do not bundle, install, execute, or redistribute the archives. Do not copy their PowerShell, EXE, HTTP bridge, LaunchAgent, JSA, or Windows COM runtime. Use only reviewed WPP object-model ideas when implementing fixed, typed adapters.

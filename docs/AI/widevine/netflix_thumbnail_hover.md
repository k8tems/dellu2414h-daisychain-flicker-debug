# Netflix thumbnail hover and Widevine initialization

On the Windows Dell U2414H DisplayPort 1.2 MST setup, the operator reported
that each observed Netflix thumbnail hover started DRM initialization and
reached the Widevine CDM instance's `Initialize()` method in
`widevinecdm.dll`. Monitor flicker or blackout was observed in association
with this sequence. The browser reproduction also produced flicker when
calling `access.createMediaKeys()` directly. [Browser reproduction notes](../../../experiments/windows_widevine_flicker/2026-12-06_151939_initialize/docs/plan.md#objective)

A standalone Python probe reproduced the blackout at the CDM instance's
`Initialize()` call. In a separate Windows ETW capture with DP Out connected,
all three symptomatic hovers issued HDCP enable requests on both display
targets. Neither of the two normal controls showed those requests. Whether
the standalone call issued the same requests and what caused the panels to
blank remain open. 
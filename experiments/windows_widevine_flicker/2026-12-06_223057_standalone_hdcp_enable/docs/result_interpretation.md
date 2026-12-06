# Standalone OPM pre-Configure validation

On December 6, 2026 at 22:37:29 JST, the probe opened the OPM output
for `DISPLAY1`. `StartInitialization`, `FinishInitialization`, and the
`OPM_GET_CONNECTOR_TYPE` request each returned `S_OK`. The authenticated
connector response reported type 10 (external DisplayPort). The probe
prepared the HDCP-enable command and stopped before `Configure`, as
requested by the validation flag. The symptom reproduction run remains
pending. [Validation transcript](../artifacts/2026-12-06_223729_pre_configure.txt)

The initial Windows chain check rejected the driver chain because the
Microsoft Digital Media Authority 2005 root was absent from the default
trust store. After pinning the root key, the current-time check still
rejected the expired NVIDIA leaf, which was valid from October 17, 2006
to October 12, 2007 UTC. The successful validation used a process-local
chain engine and a validation date of January 1, 2007 UTC.
[Initial trust failure](../artifacts/2026-12-06_223414_pre_configure.txt) ·
[Current-time validation failure](../artifacts/2026-12-06_223642_pre_configure.txt)

The root's DER RSA public key matched the key embedded in the local
`C:\Windows\System32\ci.dll`, whose Authenticode signature verified as
Microsoft Windows. The SHA-256 of the public key is
`d397f5c155034953909f29d840856abf83563eed9cba6e0b6f7f8541a020556d`.
The SHA-256 of the checked `ci.dll` is
`3ad3da41e219c7f32d68c9dd692a101526c3614f4682d2c90ca0b6f326c6491f`.

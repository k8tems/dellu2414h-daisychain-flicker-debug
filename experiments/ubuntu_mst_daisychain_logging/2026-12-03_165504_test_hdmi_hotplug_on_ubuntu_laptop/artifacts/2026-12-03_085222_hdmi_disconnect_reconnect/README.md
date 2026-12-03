# Ubuntu laptop HDMI hotplug test

## Run identity

- Run ID: `2026-12-03_085222_hdmi_disconnect_reconnect`
- Description: `hdmi_disconnect_reconnect`
- Started: 2026-12-03 08:52:22 +0000
- Host: `ubuntu`
- Status: complete

## Scope

This run records one manual HDMI disconnect/reconnect cycle between an Ubuntu
laptop and a Dell U2414H. It exercises Linux DRM connector, hotplug, EDID, and
modeset logging without DisplayPort or MST. It is not evidence about the Dell
U2414H MST flicker.

## Operator observations

- Initial state: HDMI connected
- Disconnect phase: controlled by the local controller
- Reconnect phase: controlled by the local controller
- Unexpected behavior: TODO

## Files

- `environment.txt`: system, GPU, driver, and DRM-debug context
- `disconnect/`: logs and remote timing for the HDMI disconnect
- `reconnect/`: fresh logs and remote timing for the HDMI reconnect
- `kernel-boot.log`: boot-wide kernel journal saved at finalization

## Completion

- Ended: 2026-12-03 08:52:48 +0000
- Previous `drm.debug` value restored: `0`

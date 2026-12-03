# Ubuntu laptop capture workflow test

## Run identity

- Run ID: `2026-12-03_073635_no_daisychain_end_to_end_test`
- Description: `no_daisychain_end_to_end_test`
- Started: 2026-12-03 07:36:35 +0000
- Host: `ubuntu`
- Status: complete

## Scope

This run tests the logging workflow on an Ubuntu laptop without a DisplayPort
MST daisy chain. It is not evidence about the Dell U2414H flicker.

## Operator observations

- Actual display topology: TODO
- Actions performed during capture: TODO
- Unexpected behavior: TODO

## Files

- `environment.txt`: system, GPU, driver, and DRM-debug context
- `kernel-live.log`: live kernel journal during the timed capture
- `drm-udev.log`: DRM kernel uevents during the timed capture
- `kernel-boot.log`: boot-wide kernel journal saved at finalization

## Completion

- Ended: 2026-12-03 07:36:40 +0000
- Requested duration: 3 seconds
- Previous `drm.debug` value restored: `0`

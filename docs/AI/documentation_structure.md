# Documentation structure

This repository continues the Dell U2414H and XTW100 investigation previously
conducted in `xtw100_mojibake`. Migrated findings must retain enough source and
experiment provenance to distinguish verified evidence from interpretation.

All AI-maintained documentation belongs under `docs/AI/`. The root `README.md`
is reserved for the user's human-authored project write-up.

Use this file as a task-to-document index. Read the overview for the relevant
area first, followed by any focused documents matching the task. Do not load
unrelated technical documentation merely because it is present.

## Image-handling policy

Do not open, render, inspect, or visually analyze image files stored in this
repository. In particular, skip large phone photographs even when a Markdown
document embeds or links them. Use the accompanying prose, captions,
filenames, measurements, and recorded observations to infer as much as
possible without loading the image. Image paths may be preserved or linked in
documentation without opening the files. Only inspect a repository image when
the user explicitly asks for visual analysis of that specific image.

## Current and planned documentation layout

```text
docs/
└─ AI/
   ├─ documentation_structure.md
   ├─ Ghidra/
   │  └─ script_convention.md
   ├─ project_structure/
   │  ├─ project_structure.md
   │  └─ experiments_directory.md
   ├─ logic_analyzer/
   │  └─ CH341A_logic_analyzer_test.md
   ├─ firmware_extraction/
   │  └─ sanity_check.md
   ├─ firmware/
   │  └─ pm25ld020/
   │     ├─ debug_string_comment_convention.md
   │     ├─ segmented_addressing.md
   │     └─ STDP4320_ROM.md
   ├─ CH347/
   │  └─ pin_alignment.md
   ├─ flickering/
   │  ├─ problem_statement.md
   │  ├─ test_topology.md
   │  ├─ observations.md
   │  └─ hypotheses.md
   ├─ dell_u2414h/
   │  ├─ hardware.md
   │  ├─ stdp4320.md
   │  ├─ displayport_1_2_blank_screen_recovery.md
   │  ├─ daisychain_experiments/
   │  │  └─ ubuntu_nouveau.md
   │  └─ firmware/
   │     ├─ a25l040a/
   │     │  ├─ firmware.md
   │     │  ├─ processor.md
   │     │  ├─ bank.md
   │     │  ├─ main_loop.md
   │     │  └─ interrupts.md
   │     └─ pegasus_appwithboot/
   │        ├─ chip_debug_app_ktdpisp.md
   │        └─ sections.md
   └─ xtw100/
      ├─ pin_alignment.md
      ├─ usb_packet_flow.md
      ├─ firmware/
      │  ├─ processor.md
      │  ├─ image_layout.md
      │  ├─ interrupts.md
      │  ├─ auto_detection_opcode_9.md
      │  ├─ spi_errors.md
      │  └─ labels.md
      └─ desktop_client/
         ├─ chip_definition_file_format.md
         ├─ programmer_communication_protocol.md
         ├─ device_auto_detection.md
         └─ ui.md
```

The Dell U2414H A25L040A firmware documents, XTW100 processor document, and
XTW100 desktop-client documents shown above have been created or migrated.
Other listed focused documents describe their intended destinations and may
not exist until relevant prior work is migrated or new evidence is recorded.

Keep `xtw100/firmware/` flat while it contains only a small number of focused
documents. Reconsider subdirectories when the document set grows enough that a
clear subject grouping improves navigation.

## Task-to-document index

| Task | Read first | Then read |
| --- | --- | --- |
| Understand the repository layout | `project_structure/project_structure.md` | The focused directory guide linked for the area of interest |
| Write Ghidra scripts or paste-ready PyGhidra console snippets | [Ghidra script conventions](Ghidra/script_convention.md) | The script's experiment or technical documentation |
| Create or change an experiment | `project_structure/experiments_directory.md` | The technical documents for the experiment's subject |
| Reuse the verified CH341A SPI capture configuration | `logic_analyzer/CH341A_logic_analyzer_test.md` | The technical documentation for the device being observed |
| Reproduce or characterize flickering | `flickering/problem_statement.md` | `test_topology.md`, `observations.md`, and the relevant parts of `hypotheses.md` |
| Collect or interpret DisplayPort MST evidence | `flickering/problem_statement.md` | `test_topology.md`, `observations.md`, and the relevant experiment README |
| Recover a U2414H after DP 1.2 causes a blank screen | `dell_u2414h/displayport_1_2_blank_screen_recovery.md` | The relevant DisplayPort experiment record |
| Review Ubuntu/nouveau DP 1.2 MST initialization behavior | `dell_u2414h/daisychain_experiments/ubuntu_nouveau.md` | The linked experiment result interpretation and artifacts |
| Analyze the Dell U2414H firmware image | `dell_u2414h/firmware/a25l040a/firmware.md` | The focused firmware document matching the question |
| Locate application code, boot code, initialized data, or EDIDs in the Pegasus image | [Pegasus firmware sections](dell_u2414h/firmware/pegasus_appwithboot/sections.md) | The linked region-mapping experiment |
| Look up Pegasus DPCD, GProbe, or ISP mailbox addresses used by KtdpIsp.exe | [Pegasus chip debug accesses](dell_u2414h/firmware/pegasus_appwithboot/chip_debug_app_ktdpisp.md) | The linked host tool analysis |
| Resolve Turbo186 far transfers or map PM25LD020 flash offsets | [Segmented addressing](firmware/pm25ld020/segmented_addressing.md) | The linked base-address experiment |
| Investigate unresolved `FF00` calls in the PM25LD020 image | [Segmented addressing](firmware/pm25ld020/segmented_addressing.md) | [STDP4320 internal ROM investigation](firmware/pm25ld020/STDP4320_ROM.md) |
| Review or annotate PM25LD020 debug formatter calls | [Debug string comment convention](firmware/pm25ld020/debug_string_comment_convention.md) | The linked annotation experiment |
| Identify Dell U2414H board devices or reference designators | `dell_u2414h/hardware.md` | The firmware overview for the relevant flash device, when applicable |
| Investigate the candidate STDP4320 MST branch device or its GProbe interface | `dell_u2414h/hardware.md` | [`dell_u2414h/stdp4320.md`](dell_u2414h/stdp4320.md) |
| Analyze the processor that executes the Dell firmware | `dell_u2414h/firmware/a25l040a/firmware.md` | `dell_u2414h/firmware/a25l040a/processor.md` |
| Analyze firmware banks or address mapping | `dell_u2414h/firmware/a25l040a/firmware.md` | `bank.md` |
| Analyze firmware startup or polling behavior | `dell_u2414h/firmware/a25l040a/firmware.md` | `main_loop.md` |
| Analyze firmware interrupt behavior | `dell_u2414h/firmware/a25l040a/firmware.md` | `interrupts.md` |
| Analyze the XTW100 processor or import assumptions | `xtw100/firmware/processor.md` | The relevant experiment plan and result interpretation |
| Analyze the XTW100 firmware file or address layout | `xtw100/firmware/processor.md` | `xtw100/firmware/image_layout.md` |
| Analyze XTW100 interrupt vectors or handlers | `xtw100/firmware/processor.md` | `xtw100/firmware/interrupts.md` |
| Analyze XTW100 firmware auto-detection or opcode 9 | `xtw100/firmware/auto_detection_opcode_9.md` | `xtw100/usb_packet_flow.md` and `xtw100/desktop_client/device_auto_detection.md` for cross-layer context |
| Interpret XTW100 SPI identification failures or anomalous ID bytes | `xtw100/firmware/spi_errors.md` | `xtw100/firmware/auto_detection_opcode_9.md` |
| Perform basic physical firmware-extraction setup checks | `firmware_extraction/sanity_check.md` | The focused device or programmer document matching the observed symptom |
| Find the CH347 SPI breakout orientation or Windows probe command | [`CH347/pin_alignment.md`](CH347/pin_alignment.md) | `firmware_extraction/sanity_check.md` for clip and continuity checks |
| Look up or assign XTW100 firmware labels | `xtw100/firmware/labels.md` | The focused firmware document matching the labeled behavior |
| Analyze other XTW100 embedded firmware behavior | `xtw100/firmware/processor.md` | Any focused firmware document matching the question |
| Understand the XTW100 socket or auxiliary-board orientation and recorded short-circuit incident | `xtw100/pin_alignment.md` | The relevant hardware evidence or experiment record, when available |
| Analyze the XTW100 desktop client or USB protocol | `xtw100/desktop_client/programmer_communication_protocol.md` | `device_auto_detection.md` when detection is relevant |
| Identify XTW100 desktop-client controls or UI text | `xtw100/desktop_client/ui.md` | `programmer_communication_protocol.md` for the behavior behind each operation |
| Understand or modify the XTW100 desktop-client chip list | `xtw100/desktop_client/chip_definition_file_format.md` | `programmer_communication_protocol.md` for descriptor and USB behavior |
| Understand conceptual USB packet movement between the PC and XTW100 firmware | `xtw100/usb_packet_flow.md` | The linked desktop-client protocol, firmware interrupt, and call-graph evidence |

If a required document has not been created yet, inspect the relevant source
evidence and experiment records rather than inventing the missing context.

## Scope boundaries

- Dell U2414H firmware documentation covers the monitor's A25L040A and
  PM25LD020 flash images and the Pegasus application and boot image examined
  alongside them.
- XTW100 firmware documentation concerns firmware for the programmer's
  STM32F103C8T6 controller.
- XTW100 desktop-client documentation concerns the host application and its
  communication with the programmer.
- Flickering documentation connects those supporting investigations to the
  actual goal: explaining the Dell U2414H flicker observed with DisplayPort
  1.2 and MST daisy-chaining enabled.

# Trace KtdpIsp.exe AUX-ISP packets

## Objective

Follow the user-named console function through adapter discovery, device
identification, and reachable ISP operations. Recover transfer direction,
transport, addresses, request bytes and response handling where supported by
the code. Use the logs to identify the observed Intel path and distinguish
observed activity from operations available in the executable.

## Inputs and environment

Use the active read-only Ghidra analysis of `bin/ktdpIsp/KtdpIsp.exe`,
2,383,360 bytes, SHA-256
`58851a531d21ff77252e4c3157609d2c99ca296f38c8237abd05e5edc0f1de7f`.
The Ghidra project path is `/KtdpIsp.exe`, image base `0x00400000`, 32-bit x86
Windows PE. The user supplied the function name `kinetic_aux_isp_tool_console`.
The active database spells it `kinetic_aux_isp_tool_consol` at `0x00437f40`.

The user supplied both 2022 log excerpts. Matching local text files are under
`bin/ktdpIsp/`. Their acquisition history is unknown. `KtdpISP_Console.log`
has SHA-256 `747b0273390f382d710faec930fea5382f4724bdd1d1993a2cc155e75236ab82`;
`McdpISP.log` has SHA-256
`44c9c527569a0cf2e302338401ac21d4871905d62a6e6f3bf7b590e387828dd3`.
The local `Config.ini` selects `DDC2biAddr=0x60` and firmware revision
21.42. The console log names revision 21.40.

## Procedure and expected outputs

1. Decompile the console entry and follow its calls to adapter selection and
   device information. Cross-reference the log strings to recover the decision
   tree.
2. Follow the Intel transport and the reachable ISP stages. Check constants,
   lengths and byte order against decompilation and disassembly as needed.
3. Save Ghidra responses under `artifacts/` and reconcile the code paths with
   the log excerpts in `docs/result_interpretation.md`.

Use the connected Ghidra tools. No source experiment, copied helpers, local
configuration, or experiment scripts are needed. The tool stays unexecuted
and there is no live AUX capture in this static experiment.

## KtdpISP_Console.log

~~~text
Kinetic AUX-ISP Tool (console) v6.3.0 
-------------------------------------------------------
ISP Drv File [HOST]: E:\projects\UH1500P-cai\wp_version\KST_TBT_FWUpgradeTool_template_only\KST_TBT_FWUpgradeTool\driver\STDP4320\bin\Pegasus\isptemp_spi.bin
FW BIN File [HOST]: E:\projects\UH1500P-cai\wp_version\KST_TBT_FWUpgradeTool_template_only\KST_TBT_FWUpgradeTool\driver\STDP4320\Pegasus_AppwithBootCode_0.60.21.40.bin
====================================
Sun Jun 26 14:57:21 2022
====================================
Auto scan graphics adapter...
  NVidia: Library not found!
  AMD: Loading DLL... failed!
  Intel [Intel(R) UHD Graphics]  : Init done
      0x0100 [External FP] - DPCD branch ID string [Dp1.4] not matched! Tried GP read: DDC-AUX-Read: Read nothing
      0x0200 [External FP] - Pegasus App
      0x000C [LS-PCON] - Read nothing from DPCD!Tried GP read: DDC-AUX-Read (LS-PCON): Read nothing
      0x000D [LS-PCON] - Read nothing from DPCD!Tried GP read: DDC-AUX-Read (LS-PCON): Read nothing
      0x000E [LS-PCON] - Read nothing from DPCD!Tried GP read: DDC-AUX-Read (LS-PCON): Read nothing
Graphics Adapter: Intel: 0x0200 [External FP] -  Pegasus App
[Device Information]
<  Host  > 
   Chip: Pegasus v2.0
   Current FW: App v0.60 , Boot-code: v1.1 (Customer Rev: v21.40)
   New FW: v0.60 , Boot-code: v1.1 (Customer Rev: v21.40)
~~~

## McdpISP.log

~~~text
MegaChips AUX-ISP Tool v5.1
====================================
Thu Jun 30 14:32:20 2022
====================================
Graphics adapter initialization:
Auto scan graphics adapter (DDC2bi addr: 0x60)...
  NVidia: Library not found!
  AMD: Loading DLL... failed!
  Intel [Intel(R) UHD Graphics]: Init done
     Device GUID: 0x100 [External FP]... Query error by DDC Addr 0x60
     Device ID: 0x0C: Query Error! (7) by DDC Addr (0x60)
     Device ID: 0x0D: Query Error! (7) by DDC Addr (0x60)
     Device ID: 0x0E: Query Error! (7) by DDC Addr (0x60)
     Device ID: 0x0F: Gfx Error! (invalid operation type)
     ==> No available port!
.....................................
Graphics adapter initialization:
Auto scan graphics adapter (DDC2bi addr: 0x60)...
  NVidia: Library not found!
  AMD: Loading DLL... failed!
  Intel [Intel(R) UHD Graphics]: Init done
     Device GUID: 0x100 [External FP]... Query error by DDC Addr 0x60
     Device GUID: 0x200 [External FP]... OK
.....................................
~~~

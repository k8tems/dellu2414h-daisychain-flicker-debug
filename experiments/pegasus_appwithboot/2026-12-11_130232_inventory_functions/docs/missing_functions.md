# Pegasus functions missing from the Ghidra listing

These 27 candidates each have a decoded incoming call and a matching frame setup
and far-return epilogue. Addresses are the CPU addresses shown in Ghidra. The call
sites below came from the decoded function bodies in the experiment.

| Candidate entry | Prologue | Call site(s) | `RETF` |
| --- | --- | --- | --- |
| `0x4001D2` | `PUSH BP; MOV BP,SP` | `0x40B94D`, `0x4274D5` | `0x400222` |
| `0x400F27` | `PUSH BP; MOV BP,SP` | `0x40991B` | `0x400F79` |
| `0x400FAA` | `PUSH BP; MOV BP,SP` | `0x4098E0` | `0x400FFE` |
| `0x4021C1` | `PUSH BP; MOV BP,SP` | `0x402341` | `0x4021F9` |
| `0x4021FA` | `PUSH BP; MOV BP,SP` | `0x402361` | `0x402223` |
| `0x402224` | `PUSH BP; MOV BP,SP` | `0x402376` | `0x402251` |
| `0x402252` | `PUSH BP; MOV BP,SP` | `0x40234A` | `0x40229E` |
| `0x40229F` | `PUSH BP; MOV BP,SP` | `0x402381` | `0x4022D8` |
| `0x4022D9` | `ENTER` | `0x41DA93` | `0x4023A1` |
| `0x4023A2` | `ENTER` | `0x41DA79` | `0x4024A8` |
| `0x410317` | `PUSH BP; MOV BP,SP` | `0x4138B1` | `0x4103A9` |
| `0x411FE4` | `ENTER` | `0x41380B` | `0x412136` |
| `0x412137` | `PUSH BP; MOV BP,SP` | `0x4137BD` | `0x4121CF` |
| `0x4135F9` | `ENTER` | `0x413BCE`, `0x413CAF` | `0x413868` |
| `0x413869` | `ENTER` | `0x413D3C` | `0x4139EC` |
| `0x4148AD` | `PUSH BP; MOV BP,SP` | `0x414B97`, `0x414BFC` | `0x41491D` |
| `0x4149E2` | `PUSH BP; MOV BP,SP` | `0x414BC5` | `0x414A54` |
| `0x415DE9` | `PUSH BP; MOV BP,SP` | `0x43875B` | `0x415E1F` |
| `0x41EE52` | `PUSH BP; MOV BP,SP` | `0x42811D` | `0x41EFF5` |
| `0x422EDE` | `PUSH BP; MOV BP,SP` | `0x4384D6`, `0x438C1C`, `0x438E8F` | `0x422EEC` |
| `0x423AC8` | `ENTER` | `0x42E876`, `0x42F301` | `0x423C7D` |
| `0x4249EC` | `PUSH BP; MOV BP,SP` | `0x424BDF` | `0x424A1D` |
| `0x424BD2` | `PUSH BP; MOV BP,SP` | `0x4296A9` | `0x424BE4` |
| `0x42DE75` | `ENTER` | `0x42E3CB`, `0x42E4C1` | `0x42DF1A` |
| `0x431EC1` | `PUSH BP; MOV BP,SP` | `0x43281C`, `0x432848` | `0x431EFB` |
| `0x431F14` | `ENTER` | `0x43287B` | `0x431FDB` |
| `0x4349F2` | `PUSH BP; MOV BP,SP` | `0x429134` | `0x434A03` |

[List of 325 lower-confidence candidates](low_confidence_functions.md)

[Full review CSV](../artifacts/function_review.csv) · [Experiment results](result_interpretation.md)

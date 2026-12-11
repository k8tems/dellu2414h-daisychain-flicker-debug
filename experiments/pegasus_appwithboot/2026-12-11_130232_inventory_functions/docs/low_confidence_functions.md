# Lower-confidence Pegasus function candidates

These 325 candidates have a recognized frame prologue and at least one reachable
return. The scan found no decoded incoming direct call or existing Ghidra function
entry for them. A reachable return can belong to neighboring code, so the entry
and body boundaries still need manual validation.

Addresses are shown as they appear in Ghidra. `ENTER` denotes nesting level zero.
Notes flag entries that the sweep also reached inside another decoded body.

## `0x400000–0x40FFFF`

| Candidate entry | Prologue | Reachable return(s) | Notes |
| --- | --- | --- | --- |
| `0x40030E` | `PUSH BP; MOV BP,SP` | `0x40033E RETF` |  |
| `0x40033F` | `ENTER` | `0x400365 RETF` |  |
| `0x400E1C` | `PUSH BP; MOV BP,SP` | `0x400E27 RETF` |  |
| `0x400E28` | `ENTER` | `0x400E8B RETF` |  |
| `0x400E8C` | `PUSH BP; MOV BP,SP` | `0x400EBD RETF` |  |
| `0x401139` | `PUSH BP; MOV BP,SP` | `0x4011D1 RETF` |  |
| `0x4014B3` | `ENTER` | `0x40155D RETF` |  |
| `0x401A2B` | `PUSH BP; MOV BP,SP` | `0x401A2F RETF` |  |
| `0x401A30` | `PUSH BP; MOV BP,SP` | `0x401A6C RETF` |  |
| `0x401AAA` | `PUSH BP; MOV BP,SP` | `0x401AE6 RETF` |  |
| `0x401AE7` | `PUSH BP; MOV BP,SP` | `0x401AFA RETF` |  |
| `0x401B32` | `ENTER` | `0x401B9D RETF` |  |
| `0x401BAD` | `PUSH BP; MOV BP,SP` | `0x401BD9 RETF` |  |
| `0x401C41` | `ENTER` | `0x401CE9 RETF` |  |
| `0x401D4C` | `PUSH BP; MOV BP,SP` | `0x401D70 RETF` |  |
| `0x401D71` | `PUSH BP; MOV BP,SP` | `0x401D84 RETF` |  |
| `0x401D85` | `PUSH BP; MOV BP,SP` | `0x401DC4 RETF` |  |
| `0x401DC5` | `PUSH BP; MOV BP,SP` | `0x401DC9 RETF` |  |
| `0x401FC4` | `PUSH BP; MOV BP,SP` | `0x401FF7 RETF` |  |
| `0x402038` | `PUSH BP; MOV BP,SP` | `0x40203E RETF` |  |
| `0x40203F` | `PUSH BP; MOV BP,SP` | `0x402043 RETF` |  |
| `0x402044` | `PUSH BP; MOV BP,SP` | `0x40204A RETF` |  |
| `0x402055` | `PUSH BP; MOV BP,SP` | `0x40206A RETF` |  |
| `0x40206B` | `PUSH BP; MOV BP,SP` | `0x402074 RETF` |  |
| `0x4020BB` | `PUSH BP; MOV BP,SP` | `0x4020D3 RETF` |  |
| `0x4020D4` | `PUSH BP; MOV BP,SP` | `0x4020FB RETF` |  |
| `0x4025FF` | `PUSH BP; MOV BP,SP` | `0x402718 RETF` |  |
| `0x4027A6` | `ENTER` | `0x4027D3 RETF` |  |
| `0x402A36` | `PUSH BP; MOV BP,SP` | `0x402B5E RETF` |  |
| `0x402C26` | `PUSH BP; MOV BP,SP` | `0x402C85 RETF` |  |
| `0x402CC1` | `PUSH BP; MOV BP,SP` | `0x402CC7 RETF` |  |
| `0x402CEA` | `PUSH BP; MOV BP,SP` | `0x402CEE RETF` |  |
| `0x402CEF` | `PUSH BP; MOV BP,SP` | `0x402CF3 RETF` |  |
| `0x402CF4` | `PUSH BP; MOV BP,SP` | `0x402CF8 RETF` |  |
| `0x402CF9` | `PUSH BP; MOV BP,SP` | `0x402D58 RETF` |  |
| `0x402EE5` | `ENTER` | `0x402EFE RETF` |  |
| `0x402EFF` | `PUSH BP; MOV BP,SP` | `0x402F58 RETF` |  |
| `0x402F59` | `PUSH BP; MOV BP,SP` | `0x402F7E RETF` |  |
| `0x402FEC` | `PUSH BP; MOV BP,SP` | `0x402FF0 RETF` |  |
| `0x402FF1` | `PUSH BP; MOV BP,SP` | `0x402FFE RETF` |  |
| `0x402FFF` | `PUSH BP; MOV BP,SP` | `0x403017 RETF` |  |
| `0x403018` | `PUSH BP; MOV BP,SP` | `0x40302D RETF` |  |
| `0x40313B` | `PUSH BP; MOV BP,SP` | `0x403149 RETF` |  |
| `0x403384` | `PUSH BP; MOV BP,SP` | `0x40339A RETF` |  |
| `0x40339B` | `PUSH BP; MOV BP,SP` | `0x4033E4 RETF` |  |
| `0x403560` | `ENTER` | `0x40387D RETF` |  |
| `0x40387E` | `ENTER` | `0x403A5D RETF` |  |
| `0x403A5E` | `ENTER` | `0x403B84 RETF` |  |
| `0x403C15` | `PUSH BP; MOV BP,SP` | `0x403C1E RETF` |  |
| `0x403C1F` | `PUSH BP; MOV BP,SP` | `0x403C26 RETF` |  |
| `0x4043EF` | `ENTER` | `0x4044A0 RETF` |  |
| `0x4044A1` | `ENTER` | `0x404659 RETF` |  |
| `0x40467B` | `PUSH BP; MOV BP,SP` | `0x4046A4 RETF` |  |
| `0x4046A5` | `PUSH BP; MOV BP,SP` | `0x4046FE RETF` |  |
| `0x4046FF` | `PUSH BP; MOV BP,SP` | `0x404716 RETF` |  |
| `0x4048D3` | `PUSH BP; MOV BP,SP` | `0x4048F2 RETF` |  |
| `0x4049AA` | `PUSH BP; MOV BP,SP` | `0x4049CC RETF` |  |
| `0x404A30` | `PUSH BP; MOV BP,SP` | `0x404A48 RETF` |  |
| `0x405898` | `PUSH BP; MOV BP,SP` | `0x4058A5 RETF` |  |
| `0x405A1B` | `ENTER` | `0x405BC2 RETF` |  |
| `0x405BC3` | `PUSH BP; MOV BP,SP` | `0x405C24 RETF` |  |
| `0x405C25` | `PUSH BP; MOV BP,SP` | `0x405C3E RETF` |  |
| `0x405C57` | `ENTER` | `0x405EFC RETF` |  |
| `0x406003` | `ENTER` | `0x406042 RETF` |  |
| `0x406043` | `PUSH BP; MOV BP,SP` | `0x40604A RETF` |  |
| `0x40604B` | `PUSH BP; MOV BP,SP` | `0x406052 RETF` |  |
| `0x4062C7` | `PUSH BP; MOV BP,SP` | `0x4062D6 RETF` |  |
| `0x4062D7` | `PUSH BP; MOV BP,SP` | `0x4062DE RETF` |  |
| `0x4062DF` | `PUSH BP; MOV BP,SP` | `0x4062E6 RETF` |  |
| `0x4062E7` | `PUSH BP; MOV BP,SP` | `0x4062EE RETF` |  |
| `0x406551` | `ENTER` | `0x4065A6 RETF` |  |
| `0x4065A7` | `ENTER` | `0x406610 RETF` |  |
| `0x406835` | `ENTER` | `0x40688B RETF` |  |
| `0x406912` | `PUSH BP; MOV BP,SP` | `0x406932 RETF` |  |
| `0x406950` | `PUSH BP; MOV BP,SP` | `0x406963 RETF` |  |
| `0x406C9F` | `ENTER` | `0x406EDF RETF` |  |
| `0x406EF5` | `ENTER` | `0x406F4A RETF` |  |
| `0x407FC9` | `ENTER` | `0x4080E2 RETF` |  |
| `0x409A7E` | `PUSH BP; MOV BP,SP` | `0x409A87 RETF` |  |
| `0x409FA4` | `PUSH BP; MOV BP,SP` | `0x409FBE RETF` |  |
| `0x409FBF` | `PUSH BP; MOV BP,SP` | `0x409FC8 RETF` |  |
| `0x40A953` | `ENTER` | `0x40AAC5 RETF` |  |
| `0x40AAE1` | `PUSH BP; MOV BP,SP` | `0x40AAF7 RETF` |  |
| `0x40AAF8` | `PUSH BP; MOV BP,SP` | `0x40AB10 RETF` |  |
| `0x40AB11` | `PUSH BP; MOV BP,SP` | `0x40AB27 RETF` |  |
| `0x40AB28` | `PUSH BP; MOV BP,SP` | `0x40AB4A RETF` |  |
| `0x40AB4B` | `PUSH BP; MOV BP,SP` | `0x40AB6D RETF` |  |
| `0x40AB6E` | `ENTER` | `0x40ABA1 RETF` |  |
| `0x40ABA2` | `ENTER` | `0x40ABD5 RETF` |  |
| `0x40ABD6` | `ENTER` | `0x40AC09 RETF` |  |
| `0x40AC0A` | `ENTER` | `0x40AC3D RETF` |  |
| `0x40AD75` | `PUSH BP; MOV BP,SP` | `0x40AD97 RETF` |  |
| `0x40AD98` | `PUSH BP; MOV BP,SP` | `0x40ADBA RETF` |  |
| `0x40ADBB` | `PUSH BP; MOV BP,SP` | `0x40AE28 RETF` |  |
| `0x40AE29` | `PUSH BP; MOV BP,SP` | `0x40AE97 RETF` |  |
| `0x40AE98` | `PUSH BP; MOV BP,SP` | `0x40AEAA RETF` |  |
| `0x40B313` | `PUSH BP; MOV BP,SP` | `0x40B33C RETF` |  |
| `0x40B651` | `PUSH BP; MOV BP,SP` | `0x40B6E0 RETF` |  |
| `0x40B6F0` | `ENTER` | `0x40B790 RETF` |  |
| `0x40B994` | `ENTER` | `0x40BCA9 RETF` |  |
| `0x40BCAA` | `PUSH BP; MOV BP,SP` | `0x40BCD0 RETF` |  |
| `0x40BCD1` | `PUSH BP; MOV BP,SP` | `0x40BCD5 RETF` |  |
| `0x40C276` | `PUSH BP; MOV BP,SP` | `0x40C280 RETF` |  |
| `0x40C33D` | `PUSH BP; MOV BP,SP` | `0x40C462 RETF` |  |
| `0x40C463` | `PUSH BP; MOV BP,SP` | `0x40C54F RETF` |  |
| `0x40C550` | `PUSH BP; MOV BP,SP` | `0x40C572 RETF` |  |
| `0x40C585` | `ENTER` | `0x40C71F RETF` |  |
| `0x40C720` | `PUSH BP; MOV BP,SP` | `0x40C74F RETF` |  |
| `0x40C750` | `PUSH BP; MOV BP,SP` | `0x40C7AB RETF` |  |
| `0x40C7C2` | `ENTER` | `0x40CAAA RETF` |  |
| `0x40CD0F` | `ENTER` | `0x40CF60 RETF` |  |
| `0x40D0F7` | `ENTER` | `0x40D195 RETF` |  |
| `0x40D196` | `ENTER` | `0x40D20A RETF` |  |
| `0x40D2F2` | `PUSH BP; MOV BP,SP` | `0x40D2F6 RETF` |  |
| `0x40D359` | `PUSH BP; MOV BP,SP` | `0x40D365 RETF` |  |
| `0x40D386` | `PUSH BP; MOV BP,SP` | `0x40D3AF RETF` |  |
| `0x40D3B0` | `PUSH BP; MOV BP,SP` | `0x40D3CA RETF` |  |
| `0x40D3F5` | `PUSH BP; MOV BP,SP` | `0x40D424 RETF` |  |
| `0x40D69C` | `PUSH BP; MOV BP,SP` | `0x40D6FC RETF` |  |
| `0x40D746` | `ENTER` | `0x40D797 RETF` |  |
| `0x40D7E3` | `ENTER` | `0x40D825 RETF` |  |
| `0x40D84E` | `ENTER` | `0x40D889 RETF` |  |
| `0x40D8B2` | `ENTER` | `0x40D8F1 RETF` |  |
| `0x40D996` | `PUSH BP; MOV BP,SP` | `0x40D9EC RETF` |  |
| `0x40D9ED` | `PUSH BP; MOV BP,SP` | `0x40DA4F RETF` |  |
| `0x40DA50` | `PUSH BP; MOV BP,SP` | `0x40DAA8 RETF` |  |
| `0x40DFAD` | `PUSH BP; MOV BP,SP` | `0x40DFE9 RETF` |  |
| `0x40E264` | `PUSH BP; MOV BP,SP` | `0x40E282 RETF` |  |
| `0x40E3E3` | `ENTER` | `0x40E409 RETF` |  |
| `0x40E40A` | `PUSH BP; MOV BP,SP` | `0x40E416 RETF` |  |
| `0x40E417` | `PUSH BP; MOV BP,SP` | `0x40E449 RETF` |  |
| `0x40E567` | `PUSH BP; MOV BP,SP` | `0x40E5CD RETF` |  |
| `0x40E5CE` | `PUSH BP; MOV BP,SP` | `0x40E634 RETF` |  |
| `0x40EDEC` | `PUSH BP; MOV BP,SP` | `0x40EE32 RETF` |  |
| `0x40EE33` | `PUSH BP; MOV BP,SP` | `0x40EEC7 RETF` |  |
| `0x40EEC8` | `PUSH BP; MOV BP,SP` | `0x40EEDB RETF` |  |
| `0x40F032` | `PUSH BP; MOV BP,SP` | `0x40F055 RETF` |  |
| `0x40F238` | `PUSH BP; MOV BP,SP` | `0x40F282 RETF` |  |
| `0x40F283` | `PUSH BP; MOV BP,SP` | `0x40F2AA RETF` |  |
| `0x40F2AB` | `PUSH BP; MOV BP,SP` | `0x40F2D2 RETF` |  |
| `0x40F2D3` | `PUSH BP; MOV BP,SP` | `0x40F2EA RETF` |  |
| `0x40F2EB` | `PUSH BP; MOV BP,SP` | `0x40F320 RETF` |  |
| `0x40F34C` | `PUSH BP; MOV BP,SP` | `0x40F362 RETF` |  |
| `0x40F363` | `PUSH BP; MOV BP,SP` | `0x40F408 RETF` |  |
| `0x40F976` | `PUSH BP; MOV BP,SP` | `0x40F9D2 RETF` |  |
| `0x40FE7A` | `PUSH BP; MOV BP,SP` | `0x40FEB5 RETF` |  |
| `0x40FF14` | `ENTER` | `0x410003 RETF` |  |

## `0x410000–0x41FFFF`

| Candidate entry | Prologue | Reachable return(s) | Notes |
| --- | --- | --- | --- |
| `0x4104B2` | `PUSH BP; MOV BP,SP` | `0x4105B0 RETF` |  |
| `0x4127E2` | `ENTER` | `0x4129A7 RETF` |  |
| `0x41419D` | `PUSH BP; MOV BP,SP` | `0x4141A9 RETF` |  |
| `0x41425B` | `PUSH BP; MOV BP,SP` | `0x41426A RETF` |  |
| `0x4151FD` | `PUSH BP; MOV BP,SP` | `0x41520C RETF` |  |
| `0x41522B` | `PUSH BP; MOV BP,SP` | `0x41525D RETF` |  |
| `0x415637` | `PUSH BP; MOV BP,SP` | `0x415654 RETF` |  |
| `0x415655` | `ENTER` | `0x4156A2 RETF` |  |
| `0x4156A3` | `PUSH BP; MOV BP,SP` | `0x4156FF RETF` |  |
| `0x415833` | `PUSH BP; MOV BP,SP` | `0x415854 RETF` |  |
| `0x4158E0` | `PUSH BP; MOV BP,SP` | `0x4159F1 RETF` |  |
| `0x415A99` | `ENTER` | `0x415CD2 RETF` |  |
| `0x416390` | `PUSH BP; MOV BP,SP` | `0x41639E RETF` |  |
| `0x41639F` | `PUSH BP; MOV BP,SP` | `0x416477 RETF` |  |
| `0x4164D8` | `PUSH BP; MOV BP,SP` | `0x4164F5 RETF` |  |
| `0x4165E1` | `PUSH BP; MOV BP,SP` | `0x416604 RETF` |  |
| `0x416605` | `PUSH BP; MOV BP,SP` | `0x416628 RETF` |  |
| `0x416629` | `PUSH BP; MOV BP,SP` | `0x416645 RETF` |  |
| `0x416C3D` | `ENTER` | `0x416CB5 RETF` |  |
| `0x41762A` | `ENTER` | `0x4176CF RETF` |  |
| `0x4177A7` | `PUSH BP; MOV BP,SP` | `0x4177C0 RETF` |  |
| `0x4177C1` | `PUSH BP; MOV BP,SP` | `0x4177E0 RETF` |  |
| `0x4177E1` | `PUSH BP; MOV BP,SP` | `0x417800 RETF` |  |
| `0x417801` | `PUSH BP; MOV BP,SP` | `0x4178CC RETF` |  |
| `0x4178CD` | `PUSH BP; MOV BP,SP` | `0x417A9A RETF` |  |
| `0x417E45` | `PUSH BP; MOV BP,SP` | `0x417E83 RETF` |  |
| `0x418192` | `ENTER` | `0x4181A7 RETF` |  |
| `0x41857F` | `ENTER` | `0x4185DF RETF` |  |
| `0x4185E0` | `PUSH BP; MOV BP,SP` | `0x4185F9 RETF` |  |
| `0x4185FA` | `PUSH BP; MOV BP,SP` | `0x418616 RETF` |  |
| `0x418DD8` | `PUSH BP; MOV BP,SP` | `0x418E07 RETF` |  |
| `0x419A04` | `PUSH BP; MOV BP,SP` | `0x419A12 RETF` |  |
| `0x419A13` | `PUSH BP; MOV BP,SP` | `0x419A21 RETF` |  |
| `0x41A383` | `PUSH BP; MOV BP,SP` | `0x41A387 RETF` |  |
| `0x41A455` | `PUSH BP; MOV BP,SP` | `0x41A487 RETF` |  |
| `0x41A4BE` | `PUSH BP; MOV BP,SP` | `0x41A503 RETF` |  |
| `0x41A5C6` | `PUSH BP; MOV BP,SP` | `0x41A5D0 RETF` |  |
| `0x41A5F3` | `ENTER` | `0x41A937 RETF` |  |
| `0x41A907` | `ENTER` | `0x41A937 RETF` |  |
| `0x41A987` | `ENTER` | `0x41AB02 RETF` |  |
| `0x41B178` | `ENTER` | `0x41B2CF RETF` |  |
| `0x41BA50` | `PUSH BP; MOV BP,SP` | `0x41BA74 RETF` |  |
| `0x41C4F8` | `ENTER` | `0x41C731 RETF` |  |
| `0x41D787` | `PUSH BP; MOV BP,SP` | `0x41D7A1 RETF` |  |
| `0x41DC67` | `ENTER` | `0x41DCFC RETF` |  |
| `0x41DE08` | `ENTER` | `0x41DEB7 RETF` |  |
| `0x41DEFD` | `ENTER` | `0x41DF7C RETF` |  |
| `0x41E44D` | `PUSH BP; MOV BP,SP` | `0x41E479 RETF` |  |
| `0x41E4B7` | `PUSH BP; MOV BP,SP` | `0x41E4F3 RETF` |  |
| `0x41EBE3` | `PUSH BP; MOV BP,SP` | `0x41EC46 RETF` |  |
| `0x41EC50` | `PUSH BP; MOV BP,SP` | `0x41ECB3 RETF` |  |
| `0x41ED03` | `PUSH BP; MOV BP,SP` | `0x41ED2D RETF` |  |
| `0x41F516` | `PUSH BP; MOV BP,SP` | `0x41F52D RETF` |  |
| `0x41F6E4` | `PUSH BP; MOV BP,SP` | `0x41F71E RETF` |  |
| `0x41F797` | `PUSH BP; MOV BP,SP` | `0x41F79E RETF` |  |
| `0x41F981` | `PUSH BP; MOV BP,SP` | `0x41F99C RETF` |  |
| `0x41FB1D` | `PUSH BP; MOV BP,SP` | `0x41FB7C RETF` |  |
| `0x41FECC` | `ENTER` | `0x41FFBF RETF` |  |

## `0x420000–0x42FFFF`

| Candidate entry | Prologue | Reachable return(s) | Notes |
| --- | --- | --- | --- |
| `0x420072` | `PUSH BP; MOV BP,SP` | `0x420076 RETF` |  |
| `0x42008B` | `PUSH BP; MOV BP,SP` | `0x42009F RETF` |  |
| `0x420837` | `ENTER` | `0x420885 RETF` |  |
| `0x42148C` | `PUSH BP; MOV BP,SP` | `0x4214A5 RETF` |  |
| `0x4214C0` | `PUSH BP; MOV BP,SP` | `0x421523 RETF` |  |
| `0x421574` | `PUSH BP; MOV BP,SP` | `0x42158C RETF` |  |
| `0x42158D` | `PUSH BP; MOV BP,SP` | `0x4215A5 RETF` |  |
| `0x4215A6` | `PUSH BP; MOV BP,SP` | `0x4215DA RETF` |  |
| `0x4215DB` | `PUSH BP; MOV BP,SP` | `0x42160F RETF` |  |
| `0x421610` | `PUSH BP; MOV BP,SP` | `0x421644 RETF` |  |
| `0x421645` | `PUSH BP; MOV BP,SP` | `0x421679 RETF` |  |
| `0x42167A` | `PUSH BP; MOV BP,SP` | `0x4216AE RETF` |  |
| `0x421A7A` | `PUSH BP; MOV BP,SP` | `0x421A86 RETF` |  |
| `0x422BBA` | `PUSH BP; MOV BP,SP` | `0x422BC7 RETF` |  |
| `0x422BC8` | `PUSH BP; MOV BP,SP` | `0x422BD6 RETF` |  |
| `0x422CEB` | `ENTER` | `0x422EC0 RETF` |  |
| `0x4231B5` | `PUSH BP; MOV BP,SP` | `0x4231C6 RETF` |  |
| `0x423225` | `PUSH BP; MOV BP,SP` | `0x423244 RETF` |  |
| `0x423245` | `PUSH BP; MOV BP,SP` | `0x423264 RETF` |  |
| `0x423419` | `PUSH BP; MOV BP,SP` | `0x423427 RETF` |  |
| `0x423428` | `PUSH BP; MOV BP,SP` | `0x423442 RETF` |  |
| `0x423C87` | `PUSH BP; MOV BP,SP` | `0x423C90 RETF` |  |
| `0x42429B` | `PUSH BP; MOV BP,SP` | `0x4242B6 RETF` |  |
| `0x42460A` | `PUSH BP; MOV BP,SP` | `0x424618 RETF` |  |
| `0x4247CD` | `PUSH BP; MOV BP,SP` | `0x4247FB RETF` |  |
| `0x42480C` | `PUSH BP; MOV BP,SP` | `0x42481A RETF` |  |
| `0x424963` | `PUSH BP; MOV BP,SP` | `0x424974 RETF` |  |
| `0x424975` | `PUSH BP; MOV BP,SP` | `0x424981 RETF` |  |
| `0x424A3B` | `ENTER` | `0x424BCC RETF` |  |
| `0x424BCD` | `PUSH BP; MOV BP,SP` | `0x424BD1 RETF` |  |
| `0x424ED8` | `ENTER` | `0x424F0F RETF` |  |
| `0x424F10` | `ENTER` | `0x424F47 RETF` |  |
| `0x4251D9` | `ENTER` | `0x42527E RETF` |  |
| `0x4255C6` | `PUSH BP; MOV BP,SP` | `0x4255D3 RETF` |  |
| `0x4255D4` | `PUSH BP; MOV BP,SP` | `0x4255F3 RETF` |  |
| `0x425677` | `ENTER` | `0x42568C RETF` |  |
| `0x4256AB` | `PUSH BP; MOV BP,SP` | `0x4256C8 RETF` |  |
| `0x42574C` | `PUSH BP; MOV BP,SP` | `0x425765 RETF` |  |
| `0x425766` | `PUSH BP; MOV BP,SP` | `0x42577F RETF` |  |
| `0x425A8A` | `PUSH BP; MOV BP,SP` | `0x425ACB RETF` |  |
| `0x425DA9` | `PUSH BP; MOV BP,SP` | `0x425DD2 RETF` |  |
| `0x42624E` | `ENTER` | `0x4262A9 RETF` |  |
| `0x4268D1` | `PUSH BP; MOV BP,SP` | `0x4268E3 RETF` |  |
| `0x426D6A` | `ENTER` | `0x426E0E RETF` |  |
| `0x426E0F` | `PUSH BP; MOV BP,SP` | `0x426E32 RETF` |  |
| `0x426E33` | `PUSH BP; MOV BP,SP` | `0x426ED4 RETF` |  |
| `0x426ED5` | `PUSH BP; MOV BP,SP` | `0x426EF0 RETF` |  |
| `0x42703A` | `PUSH BP; MOV BP,SP` | `0x4270AD RETF` |  |
| `0x4270AE` | `PUSH BP; MOV BP,SP` | `0x4270BA RETF` |  |
| `0x42717F` | `PUSH BP; MOV BP,SP` | `0x4271AA RETF` |  |
| `0x4271D7` | `ENTER` | `0x427277 RETF` |  |
| `0x427278` | `ENTER` | `0x427325 RETF` |  |
| `0x4275C3` | `PUSH BP; MOV BP,SP` | `0x427609 RETF` |  |
| `0x4279A6` | `ENTER` | `0x427A5F RETF` |  |
| `0x427BE0` | `ENTER` | `0x427C77 RETF` |  |
| `0x427CE1` | `ENTER` | `0x427D14 RETF` |  |
| `0x427DA3` | `ENTER` | `0x427DC4 RETF` |  |
| `0x428227` | `PUSH BP; MOV BP,SP` | `0x42826C RETF` |  |
| `0x4285E9` | `PUSH BP; MOV BP,SP` | `0x428610 RETF` |  |
| `0x428794` | `PUSH BP; MOV BP,SP` | `0x4287BD RETF` |  |
| `0x4287BE` | `PUSH BP; MOV BP,SP` | `0x4287E7 RETF` |  |
| `0x4287E8` | `PUSH BP; MOV BP,SP` | `0x428824 RETF` |  |
| `0x4288FD` | `PUSH BP; MOV BP,SP` | `0x42899B RETF` |  |
| `0x42899C` | `PUSH BP; MOV BP,SP` | `0x4289A0 RETF` |  |
| `0x428D25` | `PUSH BP; MOV BP,SP` | `0x428D29 RETF` |  |
| `0x42903C` | `PUSH BP; MOV BP,SP` | `0x42904A RETF` |  |
| `0x42904B` | `PUSH BP; MOV BP,SP` | `0x429085 RETF` |  |
| `0x4291C9` | `ENTER` | `0x42924D RETF` |  |
| `0x42924E` | `ENTER` | `0x4292EE RETF` |  |
| `0x4292F4` | `PUSH BP; MOV BP,SP` | `0x4292F8 RETF` |  |
| `0x429736` | `PUSH BP; MOV BP,SP` | `0x42976D RETF` |  |
| `0x4297AA` | `PUSH BP; MOV BP,SP` | `0x4297B4 RETF` |  |
| `0x429B8B` | `PUSH BP; MOV BP,SP` | `0x429B9A RETF` |  |
| `0x429CE8` | `PUSH BP; MOV BP,SP` | `0x429D1B RETF` |  |
| `0x429D29` | `PUSH BP; MOV BP,SP` | `0x429D45 RETF` |  |
| `0x429D63` | `PUSH BP; MOV BP,SP` | `0x429D6D RETF` |  |
| `0x429F07` | `ENTER` | `0x429F40 RETF`, `0x429F44 RETF` |  |
| `0x429F82` | `ENTER` | `0x429F9F RETF` |  |
| `0x42AC7B` | `ENTER` | `0x42AD76 RETF` |  |
| `0x42B327` | `PUSH BP; MOV BP,SP` | `0x42B333 RETF` |  |
| `0x42D925` | `PUSH BP; MOV BP,SP` | `0x42DA3C RETF` |  |
| `0x42EB36` | `PUSH BP; MOV BP,SP` | `0x42EC48 RETF` |  |
| `0x42EC51` | `ENTER` | `0x42EDA0 RETF` |  |
| `0x42F05D` | `PUSH BP; MOV BP,SP` | `0x42F073 RETF` |  |
| `0x42F822` | `ENTER` | `0x42005F RETF`, `0x43002D RETF` |  |

## `0x430000–0x43FFFF`

| Candidate entry | Prologue | Reachable return(s) | Notes |
| --- | --- | --- | --- |
| `0x43040F` | `ENTER` | `0x430F7F RETF` |  |
| `0x430F88` | `ENTER` | `0x431101 RETF` |  |
| `0x43117D` | `PUSH BP; MOV BP,SP` | `0x4311BF RETF` |  |
| `0x431852` | `ENTER` | `0x431D0B RETF` |  |
| `0x433007` | `ENTER` | `0x433143 RETF` |  |
| `0x43327D` | `ENTER` | `0x4333BE RETF` |  |
| `0x433532` | `ENTER` | `0x43361B RETF` |  |
| `0x433897` | `ENTER` | `0x433B69 RETF` |  |
| `0x433B6A` | `ENTER` | `0x433CD4 RETF` |  |
| `0x433EFC` | `PUSH BP; MOV BP,SP` | `0x433F0C RETF` |  |
| `0x433F0D` | `PUSH BP; MOV BP,SP` | `0x433F1D RETF` |  |
| `0x433F7B` | `PUSH BP; MOV BP,SP` | `0x433F9D RETF` |  |
| `0x43407F` | `ENTER` | `0x43463D RETF` |  |
| `0x43463E` | `PUSH BP; MOV BP,SP` | `0x434642 RETF` |  |
| `0x434A1A` | `ENTER` | `0x434C90 RETF` |  |
| `0x434C91` | `ENTER` | `0x434FD0 RETF` |  |
| `0x434FD1` | `PUSH BP; MOV BP,SP` | `0x434FD5 RETF` |  |
| `0x435BC9` | `ENTER` | `0x435C2C RETF`, `0x435C55 RETF` |  |
| `0x435F7B` | `ENTER` | `0x43606B RETF` |  |
| `0x4361E1` | `ENTER` | `0x43639D RETF` |  |
| `0x4369CB` | `PUSH BP; MOV BP,SP` | `0x436A3C RETF` |  |
| `0x436C93` | `ENTER` | `0x436D06 RETF` |  |
| `0x436D07` | `PUSH BP; MOV BP,SP` | `0x436D63 RETF` |  |
| `0x436D64` | `PUSH BP; MOV BP,SP` | `0x436D7A RETF` |  |
| `0x436D7B` | `PUSH BP; MOV BP,SP` | `0x436D96 RETF` |  |
| `0x436D97` | `PUSH BP; MOV BP,SP` | `0x436DEF RETF` |  |
| `0x436DF0` | `PUSH BP; MOV BP,SP` | `0x436E0D RETF` |  |
| `0x43796D` | `PUSH BP; MOV BP,SP` | `0x43798F RETF` |  |
| `0x438B36` | `ENTER` | `0x438B8E RETF` |  |
| `0x43E2E7` | `PUSH BP; MOV BP,SP` | `0x43E2EE RETF` | also reached inside another body |
| `0x43E2EF` | `PUSH BP; MOV BP,SP` | `0x43E2F6 RETF` | also reached inside another body |
| `0x43EAB4` | `ENTER` | `0x43EB5C RETF` |  |
| `0x43EBC1` | `PUSH BP; MOV BP,SP` | `0x43EC01 RETF` | also reached inside another body |
| `0x43ECA9` | `ENTER` | `0x43ED71 RETF` |  |
| `0x43ED72` | `ENTER` | `0x43EE43 RETF` |  |

[Higher-confidence candidates](missing_functions.md) · [Full review CSV](../artifacts/function_review.csv) · [Experiment results](result_interpretation.md)

# XTW100 desktop-client user interface

This document describes the visible user interface of the reference
`XTW100.exe` desktop client. The control labels and layout below were observed
in a screenshot of the application running under a Japanese Windows locale.
Operational behavior should be checked against
[`programmer_communication_protocol.md`](programmer_communication_protocol.md)
before relying on a control for erase or programming operations.

## Left control panel

From top to bottom, the left control panel contains:

1. **Chip selection box**: a drop-down used to select the target chip model.
   The observed selection was `AT24C04`.
2. **Chip capacity display**: shows the selected chip's capacity. The observed
   value was `512 B`; the Chinese label preceding it was garbled.
3. **Auto detect**: attempts to identify the connected chip automatically. A
   checkbox appears to the right of the button.
4. **Read Chip**: reads the chip contents into the application's buffer.
5. **Erase chip**: erases the selected chip. A checkbox appears to the right
   of the button.
6. **Write chip**: writes the loaded buffer to the chip. A checkbox appears to
   the right of the button.
7. **Verify chip**: compares the chip contents with the application's buffer.
   A checkbox appears to the right of the button.
8. **Auto burn**: appears to start an automated programming sequence. The
   exact included operations and stopping conditions have not yet been
   verified.
9. **Quit**: closes the application.

The checkboxes beside **Auto detect**, **Erase chip**, **Write chip**, and
**Verify chip** appear to select stages for the automated sequence, but this
interpretation has not yet been confirmed through runtime observation or
reverse engineering.

## File controls and data display

The upper-right toolbar contains:

- **Load**: loads a firmware or data file into the client buffer.
- **Save**: saves the current buffer to a file.

The main area is a hexadecimal editor with an address column, hexadecimal byte
columns, and a character representation. A status bar runs along the bottom
of the window and includes status text, elapsed time, and the visible string
`Copyright(r) yaojiedianzi Software,Inc 2014`.

The menu bar contains **File**, **Operation**, and **About** menus. Their menu
items have not yet been inventoried.

## Partial English localization and mojibake

According to the supplied application provenance, someone on the internet
partially localized this copy of the client into English. Controls such as
**Auto detect**, **Read Chip**, and **Write chip** are displayed in English,
while much of the remaining interface text is still Chinese.

When this client runs under a Japanese Windows locale, some of the remaining
Chinese text is decoded with the wrong character encoding and appears as
garbled mojibake. This is visible in at least the chip-capacity label and the
lower status bar. The garbled strings should therefore not be treated as the
intended labels or as application error codes.

## Implementation evidence

The reference executable is a 32-bit x86 application built with the
Embarcadero/Borland C++ toolchain and the VCL framework. Although it contains
Delphi runtime names such as `System::DelphiInterface`, its Borland C++ symbol
mangling and C++ namespace-qualified VCL types indicate C++Builder rather than
Delphi source code. See the reference-binary section of
[`programmer_communication_protocol.md`](programmer_communication_protocol.md)
for the executable hash and architecture.

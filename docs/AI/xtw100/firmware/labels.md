# XTW100 firmware labels

| Address | Ghidra label | Quick context |
| ---: | --- | --- |
| `0x080005EC` | `usb_copy_rx_pma_to_sram` | Copies a received endpoint payload from USB PMA into ordinary SRAM. |
| `0x08000642` | `usb_copy_tx_sram_to_pma` | Copies an outgoing payload from ordinary SRAM into USB PMA. |
| `0x080006B6` | `USB_LP_CAN_RX0_IRQHandler` | STM32F103 USB low-priority interrupt handler; dispatches USB events and endpoint callbacks. |
| `0x08000B44` | `usb_ep4_command_callback` | Endpoint 4 callback that delegates to the command receive and dispatch path. |
| `0x08000B4E` | `usb_ep5_stream_callback` | Endpoint 5 callback that selects stream receive or transmit-complete handling by event type. |
| `0x08001F20` | `recv_opcode_dispatcher` | Dispatches received endpoint 4 application commands using payload byte 1 as the opcode. |

# Ubuntu nouveau MST controller firmware failure hypotheses

## Status and evidence boundary

This is a working hypothesis log, not a confirmed diagnosis. The captured
Ubuntu behavior is summarized in
[`ubuntu_nouveau.md`](../docs/AI/dell_u2414h/daisychain_experiments/ubuntu_nouveau.md),
which links to the underlying experiment record and reviewed artifacts.

The direct observation relevant here is that MST branch discovery and initial
EDID reads through both ports succeeded. During later repeated probing, a
`REMOTE_I2C_READ` for 128 bytes from EDID offset `0x80` on port 1 received no
valid reply before the host timeout. A retry was followed by a nouveau/NVIDIA
GSP control-command failure and four sideband-header errors; a later remote
I2C read through port 2 also timed out. This establishes a failed transaction
somewhere along the host, AUX, branch, downstream I2C, and reply path. It does
not identify which participant caused the failure.

## Leading working hypothesis

The main suspect is a state-management, transaction-completion, or
reply-generation defect in firmware executing on the U2414H's MST controller.
This fits the successful initial discovery and EDID reads, failure during later
repeated probing, subsequent sideband errors, and persistent bad state.

This remains a hypothesis. It has not been established that the available
A25L040A firmware image contains code executed by the DP4320 MST controller.
The DP4320 may use internal firmware, another storage device, or configuration
supplied by the monitor's main controller. Firmware ownership must be
established before treating the existing dump as the correct analysis target.

The failed request happened to read offset `0x80`, but earlier reads of that
same offset succeeded. The suspected defect is therefore not currently
specific to `0x80`; it may instead depend on repetition, timing, transaction
state, port switching, concurrency, transfer size, or error recovery.

## Firmware failure mechanisms to investigate

A simple infinite polling loop is only one possible firmware mechanism. The
following alternatives should be considered when the responsible firmware is
located.

### 1. Lost completion event

The firmware may start a remote I2C operation and expect an interrupt or event
to complete it, but another path may clear or lose that event. The controller
could continue running while the particular request remains pending.

### 2. Invalid state-machine transition

The handler may enter a state, such as `WAITING_FOR_I2C` or
`WAITING_TO_REPLY`, for which a particular event combination has no valid next
transition. This can strand one transaction without hanging all firmware.

### 3. Race between repeated requests

A new EDID request may arrive while the prior request is completing or being
cleaned up. It could overwrite the active port, offset, expected reply length,
transaction identifier, completion flag, or reply-buffer pointer.

### 4. Stale transaction state

A completed request may leave behind a flag, counter, sequence number, port
selection, or buffer state that corrupts the next request. This is consistent
with initial reads succeeding before a later repeated read fails.

### 5. Buffer overflow or adjacent-state corruption

A 128-byte read or its encoded reply may exceed an internal buffer or trigger
an incorrect length calculation. The relevant condition may be transfer size
rather than EDID offset.

### 6. Sideband reply fragmentation defect

The firmware may successfully retrieve all 128 EDID bytes but fail while
splitting the response into MST sideband transport fragments. Incorrect
fragment length, continuation, checksum, or final-fragment handling could
prevent the host from accepting the reply.

### 7. Sequence-number mismatch

A repeated request, retry, or delayed reply may be associated with the wrong
MST transaction sequence number. The branch could send a response that the
host cannot match to its outstanding request.

### 8. Shared reply-buffer race

Transactions for the two downstream ports may share a reply buffer. Activity
on one port could overwrite or invalidate a reply being constructed for the
other port.

### 9. Incorrect retry handling

After a delayed or failed I2C operation, the firmware may leave the original
transaction marked active. The host retry could then collide with the
abandoned operation or be discarded as a duplicate.

### 10. Missing error response

The downstream I2C operation may fail normally, but the firmware may omit the
required MST NAK or error reply. A local error would then appear to the host as
silence followed by a timeout.

### 11. Port-selection defect

Switching between MST ports may leave the internal DDC/I2C controller or mux
targeting the wrong endpoint. The firmware may wait for a device that is not
actually selected.

### 12. I2C bus-recovery failure

If SDA or SCL remains asserted, the firmware should time out, attempt recovery,
reset the controller, and return an error. A defective recovery path could
leave subsequent remote reads permanently blocked.

### 13. Task or interrupt deadlock

The MST task may hold a reply resource while waiting for I2C completion, while
the I2C completion path waits for the same resource. This differs from a simple
polling loop because separate tasks or handlers are mutually blocked.

### 14. Timeout implementation defect

A timeout may exist but fail because its deadline is never armed, units are
wrong, a timer wraps, signed arithmetic is incorrect, or the timeout handler
clears the wrong transaction.

### 15. Queue exhaustion

Repeated topology and EDID probes may fill a fixed request, event, or reply
queue if completed entries are not released. Later requests would then be
unable to run or return a response.

### 16. Invalid object lifetime or pointer

A connector or topology update may release or replace port state while an EDID
request still refers to it. The firmware could corrupt memory, abandon the
transaction, or partially reset a subsystem.

### 17. Watchdog or partial subsystem reset

The MST control engine may fault and restart while the rest of the monitor
remains active. The outstanding reply would be lost while the host retains a
stale view of the topology.

### 18. HPD or topology-event interference

A downstream connection-status event may interrupt EDID handling. The firmware
could mishandle the interaction among HPD processing, topology reporting,
remote I2C access, and reply generation.

### 19. Missing silicon-erratum workaround

The DP4320 silicon may require a firmware ordering, timing, reset, or retry
workaround that this monitor revision does not apply.

### 20. Malformed but transmitted reply

The branch may transmit a reply with an invalid sideband header, route, length,
checksum, or fragment structure. The host would reject it and eventually
report a timeout even though the controller attempted to answer. The later
sideband-header errors make reply construction and parsing especially relevant
areas to investigate, but do not establish which endpoint generated the bad
state.

## Highest-priority firmware paths

If the responsible MST-controller firmware becomes available, prioritize:

1. repeated-request state cleanup and transaction reuse;
2. completion-event and timeout handling;
3. sideband reply construction, fragmentation, and sequence numbering;
4. fixed-size request and reply queues;
5. shared buffers and concurrency between ports;
6. downstream I2C error reporting and bus recovery;
7. HPD/topology changes concurrent with remote I2C operations.

Useful confirmation would require more than finding a suspicious loop. The
candidate code should be connected to the remote-I2C handler and its request,
port, length, completion, and reply state. Reproduction after a targeted patch
or instrumentation would provide much stronger causal evidence.

## Lower-priority hardware-path alternative

Codex raised a board-level hardware or signal-path problem as a plausible
alternative. The user objected that the failure is too reproducible and too
closely associated with a repeated request sequence for a simple physical
defect. Codex agreed that this makes passive routing, connector damage, or
ordinary marginal signal integrity less likely, although it does not make
hardware involvement impossible.

The inspected route runs from the full-size DisplayPort input through the
selector that chooses between full-size DisplayPort and Mini DisplayPort, then
to the square MST controller. Copper traces are passive, and the input
multiplexer is not expected to understand MST packets, remote-I2C operations,
or EDID offsets. Contrary to an earlier conversational formulation, the
multiplexer would not reliably fail because it recognized offset `0x80`. It
could only reproduce the same symptom through a repeatable electrical
condition, such as signal pattern, link activity, supply behavior, temperature,
control-pin state, or marginal AUX switching.

A physical problem could therefore corrupt or suppress a request or reply and
cause the host to time out. However, initial branch discovery, port enumeration,
and multiple complete EDID reads passed through the same upstream path before
the later failure. The persistent, sequence-dependent bad state currently
fits an active state-machine or firmware defect better than passive copper.

Board-level alternatives remain worth testing after higher-priority firmware
and host-side possibilities. Relevant candidates include the active input
selector, AUX routing, MST-controller power, reset and clock circuits, internal
DDC/I2C routing, and mode-dependent electrical loading. Comparing the full-size
DP and Mini DisplayPort inputs is a useful discriminator because they use
different selector inputs while sharing the selector output and MST controller.

The leading hypothesis remains firmware in the MST controller. Host-side
nouveau and NVIDIA GSP behavior remain competing explanations until the
transaction is observed closer to the branch or reproduced with independent
GPU drivers.

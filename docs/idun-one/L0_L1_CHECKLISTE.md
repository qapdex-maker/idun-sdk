# L0/L1-Analyse und Hardware-Checkliste

**Stand:** 2026-12-20  
**Scope:** IDUN ONE — L0 (RP2350/MCU) und L1 (RK3576/Linux/NPU)  
**Status:** Analyse und Checkliste, Stand 2026-12-20. Source-Level-Verifikation der Kernel-/Config-/DTS-Struktur; keine Hardware-Runs auf dem Sige5, keine NPU-Messung. Echte x86-Conversion-Läufe sind Pipeline-/Architektur-Beweise (SmolLM2-135M W4A16/grq, LFM2.5-230M W8A8/normal), kein Sige5-/NPU-Nachweis. x86-CPU-Werke sind Referenz.

## 1. Einordnung und Quellen

Die Flipper-Zero-Firmware (STM32) ist nicht die Quelle für L0/L1. Relevant sind:

- `flipperdevices/flipperone-mcu-firmware` (`dev`) — RP2350/MCU, Protocols, `host.h`, I²C-Register.
- `flipperdevices/flipper-linux-kernel` (`flipper-devel`) — Mainline-Kernel.
- `flipperdevices/flipperone-linux-build-scripts` (`dev`) — Kernel-/Image-Build.
- `flipperdevices/rockchip-linux` (`release-6.1`) — BSP-Kernel mit RKNPU.
- `flipperdevices/flipperone-testing` — Tests/QA.
- `flipperdevices/rkbin` — Rockchip-Boot-Blobs (DDR/Maskrom, optional BL31).

## 2. Architektur in Kurzform

- Zwei Prozessoren: RP2350 (MCU: Display, Buttons, Touchpad, LEDs, Batterie/Power, Boot/Maskrom) und RK3576 (Linux: USB, HDMI, M.2, Wi-Fi, Ethernet, Audio, NPU).
- Verbindung: SPI, I²C, UART + GPIO `BOOT_0`/`BOOT_1`/IRQ.
- MCU-Kontrakt: I²C Adresse `0x69`; CPU-State `0x0040`; Reset-Modus `0x0092`; Reset-Delay `0x0094`; zusätzlich Interrupts, Buttons/Touchpad/Headphones, LED-Brightness/Color. Protobuf-RPC für Display/Input über die Konsole.
- Der JSONL-Watcher mit `FakeMCU` ist eine obere Abstraktion, nicht die MCU-Firmware. `HostLifecycle.md` und `RPC.md` sind Stubs; `host.h`, `i2c_registers_map.h` und `assets/proto` sind die Source of Truth.

## 3. L0 — RP2350/MCU

### Befunde

- `host.h`: `CpuState` (Unknown, Bootloader, KernelInit, Online, SuspendReq, Suspend, RebootReq, PoweroffReq, ShuttingDown, PoweredOff, Restarting, KexecReq, PivotReq), `HostState` (Off, Starting, Running, NotResponding, Maskrom, Handover), `HostResetResponse` (Disabled, ResetMcu).
- `i2c_registers_map.h`: I²C `0x69`; CPU-State `0x0040`; System-Reset-Modus `0x0092`; Delay `0x0094`; Interrupts `0x0100`/`0x0104`, Masks `0x0180`/`0x0184`; Buttons/Touchpad/Headphones `0x0200`; LEDs `0x0300`/`0x0310`.
- MCU-CLI: `cpu`, `dmesg`, `saradc`, `self_check` in `applications/main`; Semantik/Target noch zu klären (insbesondere `saradc`/Power/Telemetry).
- `docs/protocols/HostLifecycle.md` und `RPC.md` sind explizite „Not written yet“-Stubs; die Header/`.proto` sind maßgeblich.
- Display läuft über SPI; Input/Screen-RPC über protobuf; L0-Watcher sollte Display/Input nicht unnötig mischen.

### Checkliste L0

- [ ] Kontrakt festnageln: `CpuState`/`HostState`/`HostResetResponse` aus `host.h`, I²C-Register aus `i2c_registers_map.h`, `.proto` aus `assets/proto`. JSONL-Adapter oder MCU-Service definieren; nicht annehmen, JSONL sei der native Weg.
- [ ] Zustands-/Zeitachse: Bootloader/KernelInit/Online/Suspend/SuspendReq/Reboot/Poweroff/ShuttingDown/PoweredOff/Restarting/KexecReq/PivotReq; Host Off/Starting/Running/NotResponding/Maskrom/Handover; Reset Disabled/ResetMcu; Timeout für `NotResponding`; `BOOT_0`/`BOOT_1`/IRQ/Maskrom-Rollen. Zu Watcher-Events (`wake/sleep/power/ping/status`) mappen.
- [ ] MCU-Services: `cpu`, `dmesg`, `saradc`, `self_check` — read-only vs. steuern; Power/Telemetry-Quelle (`saradc`/PMIC/Gauge) klären.
- [ ] Transport/Bridge: I²C-Linux-MCU-Driver vs. UART/JSONL-Watcher entscheiden. Bei JSONL: Adapter, Konkurrenz, Berechtigungen für `0x69`, Timeouts/Fehler.
- [ ] Power/Boot: PMIC-Power, Maskrom, Reset-Modus/Delay, Kexec/Pivot; Tests mit Linux aus/an, Cold Boot, Suspend/Resume, Firmware-Update.
- [ ] Telemetry/Audit: CPU-State-Übergänge, Reset-Grund, Uptime, ggf. Temperatur/Voltage; Zeitstempel/IDs, auditlogfähig, keine Secrets.
- [ ] Testmatrix: MCU-Firmware + Linux-Paar, USB/SSH, Power Bank, Update; Evidenz pro Lauf.

### Definition of Done L0

Kontrakt + Adapter implementiert; Lifecycle-/Power-/Suspend-Tests am Device grün; Evidenz (Logs/Screenshots/IDs) dokumentiert; Audit-Einträge vorhanden.

## 4. L1 — RK3576/Linux/NPU

### Befunde: Mainline vs. BSP

| Ebene | Repo / Branch | RKNPU-Treiber | Build-Config | NPU |
|---|---|---|---|---|
| Mainline | `flipper-linux-kernel` / `flipper-devel` | kein `drivers/rknpu`, kein `drivers/rockchip/rknpu` | `minconfig-mainline` + `configs/linux/*` | nein |
| BSP | `rockchip-linux` / `release-6.1` | `drivers/rknpu/*` vorhanden | `rockchip_linux_defconfig` + `configs/linux-bsp/*` | ja: `CONFIG_ROCKCHIP_RKNPU=y` |

Details:

- `build-kernel-mainline.sh`: klont `flipper-linux-kernel` (`flipper-devel`), Basis `configs/minconfig-mainline`, Fragmente `configs/linux/*`. `minconfig-mainline` enthält Flipper-One-Board-Support (MCU-Update, Input, MFD, LEDs, UCSI), aber **kein RKNPU**. `configs/linux/`: bluetooth, cameras, logo, nft, rpmb, wifi — kein NPU. Kernel-Configs nur `defconfig`, `hardening.config`, `virt.config`.
- `build-kernel-bsp.sh`: klont `rockchip-linux` (`release-6.1`), Basis `rockchip_linux_defconfig`, Fragmente `configs/linux-bsp/*` (alsa, fan, gpu, ncm, nft). Der Vendor-Defconfig hat `CONFIG_ROCKCHIP_RKNPU=y`; der Treiber ist vollständig in `drivers/rknpu/`.
- Sige5-DTS: `&rknpu` mit `rknpu-supply = <&vdd_npu_s0>` und `&rknpu_mmu`.
- In den geprüften Treiberdateien (`rknpu_drv.c`, `rknpu_mem.c`, `rknpu_mm.c`, `rknpu_debugger.c`) keine `request_firmware`/Blob-Referenzen.
- Boot-Chain: rkbin DDR-Init-Blob und Maskrom-USB-Loader immer; Vendor-BL31 optional (`USE_BL31=vendor`), sonst ARM Trusted Firmware. Das ist nicht dasselbe wie NPU-Firmware/Runtime.

**Fazit:** BSP ist der Pfad. Mainline ist kein kleiner Config-Absatz: Treiber, Kconfig, DTS und Runtime müssten zusätzlich portiert werden. Mainline für andere Board-/Feature-Tests sinnvoll.

### Checkliste L1

- [ ] BSP-Image/Kernel fixieren; am Device `/proc/config.gz` oder `/boot/config-*` prüfen: `CONFIG_ROCKCHIP_RKNPU=y`, Treiber built-in/loaded (`rknpu_top`/status).
- [ ] Sige5-DTS/Overlays: NPU-Node, `vdd_npu_s0`, `rknpu_mmu`, Power-Sequenz; keine Mainline-DTBs.
- [ ] RKNN-Runtime/Toolchain: Konvertierung 1–4B, W4A16/grq, Context 4096, Optimization 0; 1,8B und 8B; 2–3 Läufe; TTFT/tok/s/Memory/Thermal. x86-Referenz 23–25 tok/s ist kein NPU-Nachweis.
- [ ] Firmware/Blobs: Boot-Chain rkbin (DDR/Maskrom immer, BL31 optional) dokumentieren; NPU-Runtime/Firmware separat verifizieren; „blobless“ nur für den Kernel-Teil präzise formulieren.
- [ ] Integration: Agent/Watcher NPU mit CPU-Fallback; Guardrails für Context/Memory; Audit.
- [ ] E2E: MCU-Lifecycle + Linux-NPU-Smoke + Workloads/Reboots; echte Konvertierung erst mit echtem Toolkit/Modell.
- [ ] Mainline-Port nur bei explizitem Bedarf: eigenes Ticket mit Treiber/Kconfig/DTS/Runtime; nicht als Config-Fragment.

### Definition of Done L1

BSP-Image mit aktivem RKNPU; NPU-Runtime-Smoke grün; Benchmarks 2–3 Läufe mit Median; Integration/Fallback und Audit getestet; E2E/Evidenz; „blobless“-Anspruch präzise.

## 5. Test-/Acceptance-Horizont: `flipperone-testing`

- `tests/mcu`, `tests/linux`, `tests/flipctl`, `tests/e2e`; `src/fone_testing` (Adapter/Execution/Reporting); Framework/Fixtures/Preparation/Tools.
- MCU-Tests installieren das gewählte Linux-/MCU-Paar und prüfen MCU-Betrieb mit Linux aus und an. Linux-Tests: Funktional, Workloads, Reboots. Nightly pinnt um 04:00 UTC ein Bundle und läuft Linux/MCU auf getrennten Leases; MCU-PR-Smoke nutzt exakt das UF2 + gepinntes Linux-Bundle. Lokaler Baseline: SSH + USB; Managed-Smoke/Qualification über `fo-lab`-Leasings.
- Mapping: L0 → MCU-Lifecycle/Suspend/Poweroff + Adapter-Tests; L1 → Linux-NPU-Smoke + Workloads/Reboots; gesamt → E2E mit exakten Firmware-Paaren. Ergebnisse/Evidenz nach Result Contract; keine Claims ohne Device-Run.

## 6. Empfohlene Reihenfolge

1. Kontrakt + JSONL-Adapter (L0).
2. MCU-Lifecycle-/Power-Tests (L0).
3. BSP-Image + RKNPU-Config/DTS-Verifikation (L1).
4. NPU-Runtime-/Benchmark-Smoke (L1).
5. E2E über `flipperone-testing` (L0+L1).
6. Mainline-Port nur separat, falls zwingend.

## 7. Quellen

- `https://github.com/flipperdevices/flipperone-mcu-firmware` (`dev`): `docs/Architecture.md`, `docs/protocols/*`, `applications/services/host/host.h`, `applications/services/i2c_intercom/i2c_registers_map.h`.
- `https://github.com/flipperdevices/flipper-linux-kernel` (`flipper-devel`): `arch/arm64/configs/`, `drivers/rknpu` (fehlt).
- `https://github.com/flipperdevices/flipperone-linux-build-scripts` (`dev`): `build-kernel-mainline.sh`, `build-kernel-bsp.sh`, `configs/minconfig-mainline`, `configs/linux/`, `configs/linux-bsp/`.
- `https://github.com/flipperdevices/rockchip-linux` (`release-6.1`): `drivers/rknpu/`, `arch/arm64/configs/rockchip_linux_defconfig`.
- `https://github.com/flipperdevices/flipperone-testing`: README/docs.
- `https://github.com/flipperdevices/rkbin`: Boot-Blobs.

**Hinweis:** Diese Dokumentation ist eine Analyse/Checkliste, kein Hardware-Nachweis. Konkrete Werte (NPU-Tok/s, Latenzen, Konvertierungs-Ergebnisse auf dem Sige5) erst nach echten Runs mit dokumentierter Firmware-/Modell-/Toolchain-Version. Die x86-Läufe vom 20.12. dokumentieren Toolchain und Architekturabdeckung, nicht Sige5-Inferenz.
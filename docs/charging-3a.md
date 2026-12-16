# 3A charging and PD 3A in the AirSIM kernel build

The AirSIM kernel build now carries two small source patches for the U30 Air charging path. They are applied
inside the kernel tree after the MU-300 patch set by `scripts/charging-3a.py`, wired in by
`scripts/prepare-kernel-build.py`:

- `drivers/power/supply/bq256xx_charger.c`: `u30air_3a` defaults to **on**. The battery node allows 3 A; without it
  the driver caps charging at 1.98 A. This also lets a Type-C 3 A (`Rp`) source be taken as 3 A of input.
- `drivers/usb/typec/tcpm/ump9620-tcpc.c`: `UMP9620_SINK_MAX_MA` is 3000 instead of 2000. A PD charger that offers
  5 V 3 A is asked for 3 A instead of 2 A.

These patches do not change kernel configuration, DTS, the audio codec/DSP modules, the DSP reservation
(`boot/dsp-reserve.dts` / the early-reserve patch in `arch/arm64/mm/init.c`) or SIPC. The audio modules and the
DSP kernel Image are built from the same source as before, only with these two files changed.

## Artifacts

- `u30air-6.18.67-early-dsp-kernel-candidate` (`dsp-kernel.yml`): the Image now contains the bq256xx 3 A default
  (and the AirSIM DSP early reservation). There is still no PD module in this artifact.
- `u30air-6.18.67-audio-candidate` (`build.yml`): unchanged audio modules and KIT, plus
  `ump9620-tcpc.ko` built with the PD 3 A patch.

## Install and verify

1. Install the early-DSP Image as usual (see `docs/dsp-kernel-6.18.67.md`).
2. Install the audio modules and DSP reserve service as usual.
3. Replace the PD module (keep a backup), then reboot:

   ```sh
   cp /lib/modules/6.18.67/ump9620-tcpc.ko /lib/modules/6.18.67/ump9620-tcpc.ko.bak
   cp ump9620-tcpc.ko /lib/modules/6.18.67/ump9620-tcpc.ko
   ```

4. Verify after boot:

   ```sh
   cat /sys/module/bq256xx_charger/parameters/u30air_3a        # Y
   dmesg | grep "AirSIM DSP"                                    # reservation still present
   mu300-usb pd on
   # with a 5 V/3 A PD charger attached:
   dmesg | grep -i "USB PD: input current"                      # 3000 mA
   mu300-battery status                                         # battery plugin, if installed
   ```

   Without the patched PD module the PD contract still requests 2 A; the battery plugin's **3A 输入** switch sets
   `input_current_limit` to 3 A manually as a fallback.

## Limits and risk

- The PD sink still asks for **5 V only**; 9 V/20 V PDOs are not used. The charger manager's
  `cm-charge-voltage-max` is 6.5 V, so do not raise the voltage.
- The upstream `u30air_3a` change is opt-in because the author read the 3 A registers back but did not measure 3 A
  into the battery. Treat this build as experimental and watch temperature/charging current.
- 3 A charging heats the battery; `mu300-power`'s 45/40 °C guard and the battery plugin's temperature switches still
  apply. Keep the battery cool and test AirSIM voice calls while charging.
- A battery charger/PPS source advertising 20 V or 7 A does not help: the U30 Air side only requests 5 V and the
  battery/charger path allows at most 3 A charge current.

## Rollback

- Kernel Image: `mu300-update rollback-boot` (as in the DSP kernel document).
- PD module: copy `ump9620-tcpc.ko.bak` back and reboot.
- Battery plugin: turn its master switch off; it restores `mu300-power`'s native 45/40 °C control and 2 A input.

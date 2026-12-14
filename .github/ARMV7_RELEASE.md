# Native ARMv7 release gate

The standard Linux ARM64 runner label does not promise 32-bit compatibility. In the weekly run [49303850173](https://github.com/adybag14-cyber/termux-app/actions/runs/49303850173), the APT ARMv7 job hit `exec format error` on its first Bionic shell while Pacman ARMv7 on another ARM64 runner succeeded.

- Before building, each ARMv7 job compiles a static Go program with GOARCH=arm and GOARM=7, checks its ELF header, and asks the host kernel to execute it. Compilation is local, not a package download. The job does not register an emulator or change the host security policy.
- Only an exact ENOEXEC at that point is eligible for one new scheduling attempt. A second incompatible machine fails the required gate. A build error, a failed smoke test, an upload failure or another probe error never triggers a replacement.
- On an eligible machine, build from the same resolved upstream SHA. Run the normal Termux smoke test and verify both the Docker architecture and the 32-bit ARM ELF header of the Bash that actually ran. Upload the archive, checksum and source note.
- Both managers must have separate successful artifact receipts. The release cannot rely on a green probe or on a different architecture in place of ARMv7.

The alternate job is supposed to be skipped when its primary host was compatible. If the required gate is red, inspect the exact probe, build or upload failure before scheduling more work. A compatible allocation is not guaranteed. Do not disable the gate or publish a partial Docker set.

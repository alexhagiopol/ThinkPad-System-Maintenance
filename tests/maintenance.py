"""Exercise recovery scripts with temporary installations and simulated services."""

from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import subprocess

repo = Path(__file__).resolve().parents[1]

def run(cmd, work, env, success=True):
    result = subprocess.run(cmd, cwd=work, env=env, text=True, capture_output=True)
    assert (result.returncode == 0) == success, (cmd, result.returncode, result.stdout, result.stderr)
    return result.stdout + result.stderr

def write(path, content, executable=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    if executable:
        path.chmod(0o755)

def main():
    with TemporaryDirectory(prefix="thinkpad-fixtures-") as directory:
        work = Path(directory)
        tools = work / "bin"
        home = work / "user home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), PATH=f"{tools}:{os.environ['PATH']}", TEST_DIR=str(work), MOCK_VERSION="1.6.2")
        write(tools / "pipewire", """#!/bin/bash
    printf 'Linked with libpipewire %s\n' "$MOCK_VERSION"
    """, True)
        write(tools / "systemctl", """#!/bin/bash
    printf '%s\\n' "$*" >> "$TEST_DIR/systemctl-events"
    if [[ $FAIL_RESTART && $2 == restart && ! -e "$TEST_DIR/restart-failed" ]]; then
        touch "$TEST_DIR/restart-failed"
        exit 1
    fi
    """, True)
        switch = ["bash", str(repo / "libcamera/switch.sh")]
        prefix = home / ".local/opt/thinkpad-libcamera-0.8.0"
        plugin = prefix / "spa-0.2/libcamera/libspa-libcamera.so"
        write(plugin, "local plugin")
        pw, wp = [home / ".config/systemd/user" / f"{service}.service.d/60-camera-08.conf"
                  for service in ("pipewire", "wireplumber")]
        write(wp, "custom user override")
        result = run(switch + ["enable", "--stage"], work, env, False)
        assert "Unexpected contents" in result
        assert not pw.exists() and wp.read_text() == "custom user override"
        wp.unlink()
        result = run(switch + ["enable", "--stage"], work, dict(env, MOCK_VERSION="1.6.3"), False)
        assert "built for PipeWire 1.6.2" in result
        assert not pw.exists() and not wp.exists()
        run(switch + ["enable"], work, dict(env, FAIL_RESTART="1"), False)
        assert not pw.exists() and not wp.exists()
        run(switch + ["enable", "--stage"], work, env)
        assert pw.read_bytes() == wp.read_bytes() == (repo / "libcamera/config/60-camera-08.conf").read_bytes()
        (work / "restart-failed").unlink()
        run(switch + ["rollback"], work, dict(env, FAIL_RESTART="1"), False)
        assert pw.exists() and wp.exists()
        run(switch + ["rollback", "--stage"], work, env)
        assert not pw.exists() and not wp.exists()
        run(switch, work, env, False)
        print("Camera switch: preflight, compatibility, staging, and rollback after service failure passed.")

        staged_project = work / "staged-build"
        staged_project.mkdir()
        for name in ("env.sh", "install-build.sh"):
            shutil.copy(repo / "libcamera" / name, staged_project / name)
        write(tools / "meson", """#!/bin/bash
    dest="$DESTDIR$HOME/.local/opt/thinkpad-libcamera-0.8.0"
    mkdir -p "$dest/lib/libcamera/ipa"
    printf 'verified IPA\\n' > "$dest/lib/libcamera/ipa/ipa_softisp.so"
    """, True)
        write(staged_project / "plugin.sh", """#!/bin/bash
    set -e
    [[ ! $FAIL_PLUGIN ]] || exit 2
    mkdir -p "$DESTDIR$HOME/.local/opt/thinkpad-libcamera-0.8.0/spa-0.2/libcamera"
    printf 'new plugin\\n' > "$DESTDIR$HOME/.local/opt/thinkpad-libcamera-0.8.0/spa-0.2/libcamera/libspa-libcamera.so"
    """)
        write(staged_project / "build/src/apps/ipa-verify/ipa_verify", """#!/bin/bash
    [[ ! $FAIL_IPA ]] && [[ -s $1 && $LD_LIBRARY_PATH == "$DESTDIR"* ]]
    """, True)
        install = ["bash", "install-build.sh"]
        build_env = dict(env, THINKPAD_USE_SYSTEM_TOOLCHAIN="1")
        for failure in ("FAIL_IPA", "FAIL_PLUGIN"):
            run(install, staged_project, dict(build_env, **{failure: "1"}), False)
            assert plugin.read_text() == "local plugin"
            assert not list(prefix.parent.glob(".thinkpad-camera-install.*"))
        run(install, staged_project, build_env)
        assert plugin.read_text() == "new plugin\n"
        backups = list(prefix.parent.glob(f".thinkpad-camera-install.*/**/{plugin.name}"))
        assert len(backups) == 1 and backups[0].read_text() == "local plugin"
        run(["sha256sum", "--check", "installed.local.sha256"], prefix, build_env)
        print("Camera install: failed builds preserve the active installation; replacement retains a verified rollback copy.")

        fixture = work / "link-fixture"
        write(fixture / "desktop/links.tsv", ".config/test1\tsource1\n.config/test2\tsource2\n")
        shutil.copy(repo / "desktop/restore-links.sh", fixture / "desktop/restore-links.sh")
        write(home / ".config/test1", "preexisting")
        write(fixture / "source1", "new content 1")
        links = ["bash", "desktop/restore-links.sh"]
        run(links + ["--apply"], fixture, env, False)
        assert not (home / ".config/test1").is_symlink() and (home / ".config/test1").read_text() == "preexisting"
        write(fixture / "source2", "new content 2")
        run(links + ["--apply"], fixture, env)
        run(links + ["--check"], fixture, env)
        assert (home / ".config/test1").is_symlink() and (home / ".config/test2").is_symlink()
        assert [f.read_text() for f in home.glob(".thinkpad-settings-backup.*/.config/test1")] == ["preexisting"]
        print("Desktop links: missing source leaves settings intact; complete install keeps a backup.")

        path = "usr/lib/firmware/intel/ipu/ipu7ptl_fw.bin.zst"
        image_dir = work / "archive"
        archived = image_dir / path
        disk = work / "disk/ipu7ptl_fw.bin.zst"
        write(archived, "correct firmware")
        write(disk, "correct firmware")
        image = work / "initrd.img"
        with image.open("wb") as output:
            subprocess.run(["cpio", "-o", "-H", "newc", "--quiet"], cwd=image_dir,
                           input=(path + "\n").encode(), stdout=output, check=True)
        script = (repo / "ipu7/boot-firmware.sh").read_text()
        check = script[script.index("archive_has_firmware() {"):script.index("remove_legacy_hook() {")]
        verify = ["bash", "-c", 'set -euo pipefail; initrd=$1; firmware=$2\n' + check + "\narchive_has_firmware",
                  "test-firmware", str(image), str(disk.with_suffix("")).lstrip("/")]
        run(verify, work, env)
        write(disk, "different bytes")
        run(verify, work, env, False)
        print("IPU7 firmware: lsinitrd accepts a matching file and rejects stale bytes at the same path.")

        repair = (repo / "ipu7/repair.sh").read_text()
        root_script = repair.split("<<'ROOT'\n", 1)[1].split("\nROOT\n", 1)[0]
        root_script = root_script.replace("export PATH=/usr/sbin:/usr/bin:/sbin:/bin\n", "")
        root_script = root_script.replace("/run/lock/thinkpad-ipu7-boot-firmware.lock", '"$TEST_DIR/boot.lock"')
        write(tools / "update-initramfs", """#!/bin/bash
printf 'new boot image' > "$BOOT_IMAGE"
[[ ! $FAIL_UPDATE ]]
""", True)
        write(tools / "lsinitramfs", """#!/bin/bash
[[ -s $1 && ! $FAIL_LIST ]]
""", True)
        image_env = dict(env, BOOT_IMAGE=str(image))
        rebuild = ["bash", "-c", root_script, "test-refresh", "test-kernel", str(image)]
        for failure in ("FAIL_UPDATE", "FAIL_LIST"):
            write(image, "original image")
            run(rebuild, work, dict(image_env, **{failure: "1"}), False)
            assert image.read_text() == "original image"
        run(rebuild, work, image_env)
        assert image.read_text() == "new boot image"
        print("IPU7 driver: a failed boot image rebuild or verification restores the previous image.")

        dkms = repo / "ipu7/dkms"
        source = work / "capture"
        run(["bash", str(dkms / "prepare.sh"), str(source)], work, env)
        queue = (source / "ipu7-isys-queue.c").read_text()
        assert queue.count(".buf_finish = x1_capture_sync") == 1
        assert queue.count("x1_capture_sync(vb);") == 1
        assert "intel-ipu7-objs" not in (source / "Kbuild").read_text()
        write(tools / "modinfo", '#!/bin/bash\ncat "$3"\n', True)
        compatibility = ["bash", "-c", """
            set -eu
            install_tree=$TEST_DIR/modules
            dkms_tree=$TEST_DIR/dkms
            kernelver=$1 arch=x86_64
            source capture/dkms.conf
            [[ $AUTOINSTALL == yes && $kernelver =~ $BUILD_EXCLUSIVE_KERNEL ]]
        """, "test-dkms"]
        def fixture(kernel):
            tree = work / "modules" / kernel
            ipu = tree / "kernel/drivers/staging/media/ipu7"
            write(ipu / "intel-ipu7-isys.ko.zst", "BBA403B7CAFDF4F80D95AC3")
            write(ipu / "intel-ipu7.ko.zst", "298EC23490B8CA87B7E456A")
            write(tree / "build/Module.symvers", "0x097e38cd ipu7_dma_sync_sgtable")
            return tree, ipu

        for kernel in ("7.0.0-48-generic", "7.1.0-57-generic"):
            fixture(kernel)
            run(compatibility + [kernel], work, env, False)
        kernel = "7.0.0-57-generic"
        for changed in ("kernel/drivers/staging/media/ipu7/intel-ipu7-isys.ko.zst",
                        "kernel/drivers/staging/media/ipu7/intel-ipu7.ko.zst",
                        "build/Module.symvers", "updates/thinkpad-ipu7/intel-ipu7-isys.ko"):
            tree, _ = fixture(kernel)
            run(compatibility + [kernel], work, env)
            write(tree / changed, "different")
            run(compatibility + [kernel], work, env, False)
        print("IPU7 DKMS: compatible update accepted, incompatible drivers and legacy overrides skipped.")

        select = ["bash", str(repo / "libcamera/tuning/select.sh")]
        active_profile = home / ".config/libcamera/ipa/softisp/imx471.yaml"
        assert not active_profile.exists()
        run(select + ["warm-highlights", "--stage"], work, env)
        assert active_profile.read_bytes() == (repo / "libcamera/tuning/warm-highlights.yaml").read_bytes()
        run(select + ["warm", "--stage"], work, env)
        assert active_profile.read_bytes() == (repo / "libcamera/tuning/warm.yaml").read_bytes()
        run(select + ["nonexistent", "--stage"], work, env, False)
        write(active_profile, "custom local tuning\n")
        run(select + ["warm-highlights", "--stage"], work, env, False)
        assert active_profile.read_text() == "custom local tuning\n"
        print("Camera tuning: fresh install, switching, and unrecognized edit preservation passed.")

        setup_script = (repo / "ipu7/dkms/setup.sh").read_text()
        rebuild_fn = setup_script[setup_script.index("rebuild_initrd() {"):setup_script.index("# Avoid rebuilding")]
        rebuild_fn = rebuild_fn.replace("/run/lock/thinkpad-ipu7-boot-firmware.lock", '"$TEST_DIR/dkms-boot.lock"')
        write(tools / "lsinitrd", """#!/bin/bash
[[ -s $1 && ! $FAIL_LIST ]]
""", True)
        dkms_rebuild = ["bash", "-c", "set -euo pipefail\nfail() { echo \"$*\" >&2; exit 1; }\n"
                        + rebuild_fn + "\nrebuild_initrd test-kernel \"$1\"", "test-dkms-initrd", str(image)]
        for failure in ("FAIL_UPDATE", "FAIL_LIST"):
            write(image, "original dkms image")
            run(dkms_rebuild, work, dict(image_env, **{failure: "1"}), False)
            assert image.read_text() == "original dkms image"
        run(dkms_rebuild, work, image_env)
        assert image.read_text() == "new boot image"
        print("IPU7 DKMS initrd: fallback rebuild and atomic rollback passed.")

        env_fallback = run(["bash", "-c", 'source "$1"; printf "%s|%s\n" "$CC" "$CXX"',
                            "test-env", str(repo / "libcamera/env.sh")], work, env)
        assert env_fallback.strip() == "/usr/bin/gcc|/usr/bin/g++"
        print("Camera env: partial toolchain fallback to system compiler passed.")


if __name__ == "__main__":
    main()

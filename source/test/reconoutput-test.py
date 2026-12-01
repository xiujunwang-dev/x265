#!/usr/bin/env python3
# Copyright (C) 2026 MulticoreWare, Inc
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program; if not, write to the Free Software
# Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02111, USA.
#
# This program is also available under a commercial proprietary license.
# For more information, contact us at license @ x265.com.

"""Check ReconOutputTest coverage, option validation and failure diagnostics."""

import argparse
from pathlib import Path
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path, help="path to ReconOutputTest")
    args = parser.parse_args()
    binary = args.binary.resolve()
    cases = 0

    with tempfile.TemporaryDirectory(prefix="reconoutput-test-") as directory:
        root = Path(directory)
        source = root / "input.yuv"
        source.write_bytes(bytes([128]) * (128 * 128 * 3 // 2 * 24))
        short = root / "short.yuv"
        short.write_bytes(source.read_bytes()[:100])
        command = [str(binary), str(source), "128", "128", "24", "24", "preset=ultrafast"]

        def check(name, options, status, diagnostic, path=None, frames=None):
            nonlocal cases
            run = command + options
            if path is not None:
                run[1] = str(path)
            if frames is not None:
                run[5] = str(frames)
            result = subprocess.run(run, capture_output=True, text=True, timeout=120, cwd=root)
            output = result.stdout + result.stderr
            if result.returncode != status or diagnostic not in output:
                raise AssertionError("%s: exit=%d\n%s" % (name, result.returncode, output))
            if status and "Bitstreams, reconstructed pixels and metadata match" in output:
                raise AssertionError("%s: failure was reported as a pass\n%s" % (name, output))
            cases += 1

        check("valid coverage", [], 0, "Bitstreams, reconstructed pixels and metadata match")
        check("no B frames", ["bframes=0"], 1, "deferred reconstruction was not tested")
        check("one frame", [], 1, "deferred reconstruction was not tested", frames=1)
        controlled = [
            "sao=0", "no-sao=1", "nosao=1", "--sao=1", "hash=1", "psnr=1", "ssim=1",
            "input-res=64x64", "input_res=64x64", "input-csp=i444", "fps=30", "total-frames=1",
            "info=1", "no-info=1", "repeat-headers=0", "no-repeat-headers=1", "log=debug", "log-level=debug",
        ]
        for option in controlled:
            check(option, [option], 2, "Option is controlled by the test or positional arguments")
        check("malformed option", ["bframes="], 2, "Invalid test option")
        check("unknown option", ["unknown-option=1"], 1, "Invalid encoder option")
        check("invalid preset", ["preset=unknown"], 1, "Invalid preset")
        check("invalid settings", ["ctu=8"], 1, "Cannot open encoder with the requested settings")
        check("missing input", [], 1, "Cannot open input", path=root / "missing.yuv")
        check("short input", [], 1, "is too short at frame 0", path=short)

    print("Passed %d reconstruction output validation cases." % cases)


if __name__ == "__main__":
    main()

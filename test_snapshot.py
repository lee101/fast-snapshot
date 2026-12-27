import os
import subprocess as sp
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RUNNER = Path(__file__).resolve().with_name("fast-snapshot")


class SnapshotTest(unittest.TestCase):
    def test_worktrees(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a", Path(tmp) / "b"
            sp.run(["git", "init", "-q", a], check=True)
            (a / "src").mkdir()
            (a / "Cargo.toml").write_text(
                '[package]\nname="probe"\nversion="0.1.0"\nedition="2021"\n'
            )
            (a / "src/main.rs").write_text(
                'mod value; fn main(){print!("{}",value::X)}'
            )
            sp.run(
                ["cargo", "+nightly", "generate-lockfile", "--offline"],
                cwd=a,
                check=True,
            )
            sp.run(["git", "add", "."], cwd=a, check=True)
            sp.run(
                [
                    "git",
                    "-c",
                    "user.name=bench",
                    "-c",
                    "user.email=bench@example.invalid",
                    "commit",
                    "--no-gpg-sign",
                    "-qm",
                    "probe",
                ],
                cwd=a,
                check=True,
            )
            sp.run(["git", "worktree", "add", "-q", "--detach", b], cwd=a, check=True)

            def edit(tree, value):
                path = tree / "src/value.rs"
                path.write_text(f"pub const X:u8={value};")
                os.utime(path, (1700000000, 1700000000))

            def run(tree):
                sp.run([RUNNER, "build"], cwd=tree, check=True)
                return read(tree)

            def read(tree):
                return sp.check_output([tree / "target/fast-snapshot/debug/probe"])

            edit(a, 1)
            edit(b, 2)
            self.assertEqual(run(a), b"1")
            self.assertEqual(run(b), b"2")
            self.assertEqual(read(a), b"1")
            edit(a, 3)
            edit(b, 4)
            with ThreadPoolExecutor(2) as pool:
                self.assertEqual(list(pool.map(run, [a, b])), [b"3", b"4"])
            (a / "src/value.rs").unlink()
            failed = sp.run([RUNNER, "check"], cwd=a, capture_output=True, check=False)
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn(b"E0583", failed.stderr)
            self.assertEqual(read(b), b"4")


if __name__ == "__main__":
    unittest.main()

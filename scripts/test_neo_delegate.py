import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_SCRIPTS = ROOT / ".agents" / "skills" / "neo-delegate" / "scripts"


class NeoDelegateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SKILL_SCRIPTS))
        import dispatch
        import managed

        cls.dispatch = dispatch
        cls.managed = managed

    def test_dispatch_configuration(self):
        self.assertEqual(self.dispatch.NEO, ROOT)
        self.assertEqual(self.dispatch.MODEL, "opencode-go/deepseek-v4.1-flash")

    def test_managed_target_allows_repo_file(self):
        self.assertEqual(
            Path(self.managed.target("scripts/test_neo_delegate.py")).resolve(),
            Path(__file__).resolve(),
        )

    def test_managed_target_rejects_git_config(self):
        with self.assertRaises(ValueError):
            self.managed.target(".git/config")

    def test_managed_target_rejects_disallowed_paths(self):
        for path in (
            "../outside.py",
            "/etc/passwd",
            ".agents/skills/neo-delegate/SKILL.md",
            "scripts/../TASKS.md",
        ):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    self.managed.target(path)


if __name__ == "__main__":
    unittest.main()

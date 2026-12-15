"""Ensure frozen Launcher can import the signed 0.9 source application."""
import ast
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]


class FrozenLauncher090Imports(unittest.TestCase):
    def test_launcher_collects_090_runtime_modules(self):
        source=(ROOT/'ci'/'build_windows_launcher.py').read_text(encoding='utf-8')
        tree=ast.parse(source)
        literals={node.value for node in ast.walk(tree)
                  if isinstance(node,ast.Constant) and isinstance(node.value,str)}
        required={
            'production_bootstrap_090','g1_integrated_host_090',
            'production_context_090','production_live_090',
            'recording_sink_090','live_service_090','live_protocol_090',
            'ui.app_shell_090','ui.live_screens_090',
            'ui.owned_replay_host_090','ui.legacy_actions_port_090',
            'ui.qa_theme_090','ui.feedback_privacy_090',
        }
        self.assertFalse(required-literals,required-literals)
        for module in required:
            path=ROOT/'app'/Path(*module.split('.'))
            self.assertTrue(path.with_suffix('.py').is_file(),module)


if __name__=='__main__':
    unittest.main()

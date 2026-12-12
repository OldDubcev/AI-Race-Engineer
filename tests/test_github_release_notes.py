"""Published release descriptions and future creation must be informative."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
NOTES = ROOT / 'docs' / 'release-notes'
TAGS = (
    'v0.4.1','v0.4.2','v0.4.3','v0.5.0','v0.5.1','v0.5.2',
    'v0.6.0','v0.6.1','v0.7.0',
)
PLACEHOLDER = 'Signed release. Application and Version Manager update'


class GitHubReleaseNotesTests(unittest.TestCase):
    def test_existing_published_releases_have_detailed_notes(self):
        for tag in TAGS:
            with self.subTest(tag=tag):
                content = (NOTES / (tag+'.md')).read_text(encoding='utf-8')
                self.assertIn(tag, content.splitlines()[0])
                self.assertGreater(len(content), 500)
                self.assertGreaterEqual(content.count('### '), 2)
                self.assertNotIn(PLACEHOLDER, content)
    def test_future_releases_require_notes_file(self):
        flow = (ROOT / '.github/workflows/publish-release.yml').read_text('utf-8')
        self.assertIn('docs/release-notes/', flow)
        self.assertIn('--notes-file "$NOTES"', flow)
        self.assertIn('if [[ ! -s "$NOTES" ]]', flow)
        self.assertNotIn('--notes "Signed release.', flow)
    def test_sync_updates_only_release_body_via_gh_release_edit(self):
        flow = (ROOT / '.github/workflows/sync-release-notes.yml').read_text('utf-8')
        self.assertIn('gh release edit "$tag"', flow)
        self.assertIn('--notes-file "$file"', flow)
        self.assertIn('branches: [main]', flow)
        self.assertIn('contents: write', flow)
        self.assertNotIn('gh release delete ', flow)
        self.assertNotIn('gh release upload ', flow)


if __name__ == '__main__':
    unittest.main()

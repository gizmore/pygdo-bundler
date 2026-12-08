import unittest
from unittest.mock import patch

from gdo.bundler.CSSMinifier import CSSMinifier, rebase_css_urls


class CSSMinifierTest(unittest.TestCase):
    def test_fonts_are_rebased_from_the_original_stylesheet(self):
        root = '/gdo/icon_fa/node_modules/@fortawesome/fontawesome-free'
        css = '@font-face { src: url("../webfonts/fa-brands-400.woff2") format("woff2"); }'
        with (patch('gdo.bundler.CSSMinifier.Application.file_path', side_effect=lambda path: '/local/' + path),
              patch('gdo.bundler.CSSMinifier.Files.get_contents', return_value=css) as read):
            result = CSSMinifier([]).minify(f'{root}/css/all.css?v=revision')
        read.assert_called_once_with(f'/local{root}/css/all.css')
        self.assertIn(f'url("{root}/webfonts/fa-brands-400.woff2")', result)

    def test_relative_paths_preserve_query_fragment_and_css_escaping(self):
        css = r'''@import "theme/print.css" print; a { background: image(url(../img/a\(b\).png?v=1#name)); }'''
        result = rebase_css_urls(css, '/gdo/demo/css/default.css')
        self.assertIn('"/gdo/demo/css/theme/print.css" print', result)
        self.assertIn('url("/gdo/demo/img/a(b).png?v=1#name")', result)

    def test_absolute_inline_and_fragment_urls_and_plain_strings_are_not_rewritten(self):
        css = '''a { a: url(/root.svg); b: url(//cdn.example/a.png); c: url(https://example/a.png);
                   d: url("data:image/svg+xml,<svg/>"); e: url(#mask); content: "url(fake.png)"; }'''
        self.assertEqual(css, rebase_css_urls(css, '/gdo/demo/css/default.css'))

    def test_asset_revision_changes_the_existing_bundle_hash(self):
        old = CSSMinifier(['/gdo/demo/css/default.css?v=r1-av1']).get_output_hash()
        new = CSSMinifier(['/gdo/demo/css/default.css?v=r1-av2']).get_output_hash()
        self.assertNotEqual(old, new)

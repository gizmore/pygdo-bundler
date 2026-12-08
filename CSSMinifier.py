import re
from urllib.parse import urljoin

import rcssmin
import tinycss2
from tinycss2.serializer import serialize_string_value

from gdo.base.Application import Application
from gdo.base.DBLock import DBLock
from gdo.base.Exceptions import GDOException
from gdo.base.GDO_Module import GDO_Module
from gdo.base.Util import Files, Strings
from gdo.core.GDT_MD5 import GDT_MD5
from gdo.ui.GDT_Page import GDT_Page


def rebase_css_urls(css: str, source_url: str) -> str:
    def relative_url(value):
        if not value or value.startswith(('/', '#')) or re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', value):
            return value
        return urljoin(source_url, value)

    def quoted(value):
        return f'"{serialize_string_value(value)}"'

    def rebase_string(token):
        value = relative_url(token.value)
        if value != token.value:
            token.value = value
            token.representation = quoted(value)

    def visit(tokens):
        import_url = False
        for token in tokens:
            kind = token.type
            if kind in ('whitespace', 'comment'):
                continue
            if kind == 'url':
                value = relative_url(token.value)
                if value != token.value:
                    token.value = value
                    token.representation = f'url({quoted(value)})'
            elif kind == 'string' and import_url:
                rebase_string(token)
            elif kind == 'function':
                if token.lower_name == 'url':
                    first = next((arg for arg in token.arguments if arg.type not in ('whitespace', 'comment')), None)
                    if first is not None and first.type == 'string':
                        rebase_string(first)
                else:
                    visit(token.arguments)
            elif kind in ('{} block', '[] block', '() block'):
                visit(token.content)
            import_url = kind == 'at-keyword' and token.lower_value == 'import'

    tokens = tinycss2.parse_component_value_list(css)
    visit(tokens)
    return tinycss2.serialize(tokens)


class CSSMinifier:

    _files: list[str]

    def __init__(self, files: list[str]):
        self._files = files

    def get_output_hash(self) -> str:
        return GDT_MD5.hash_for_str("|".join(self._files))

    def get_output_path(self):
        return Application.file_path(f'assets/{self.get_output_hash()}.css')

    def get_output_url(self):
        return f'/assets/{self.get_output_hash()}.css?{GDO_Module.av_cache_key()}'

    def execute(self):
        out_path = self.get_output_path()
        out_content = ''
        external, internal = [], []
        for file_name in self._files:
            (external if file_name.startswith('//') or not file_name.startswith('/') else internal).append(file_name)
        if not Files.is_file(out_path):
            try:
                with DBLock('css_minify', 1):
                    for file_name in internal:
                        out_content += self.minify(file_name)
                    Files.put_contents(out_path, out_content)
            except GDOException as ex:
                pass
        external.append(self.get_output_url())
        GDT_Page._css = external

    def minify(self, file_name: str):
        source_url = Strings.substr_to(file_name, '?', file_name)
        path = Application.file_path(source_url.lstrip('/'))
        return rcssmin.cssmin(rebase_css_urls(Files.get_contents(path), source_url))

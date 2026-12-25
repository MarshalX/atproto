# Configuration file for the Sphinx documentation builder.
#
# This file only contains a selection of the most common options. For a full
# list see the documentation:
# http://www.sphinx-doc.org/en/master/config

# -- Path setup --------------------------------------------------------------

# If extensions (or modules to document with autodoc) are in another directory,
# add these directories to sys.path here. If the directory is relative to the
# documentation root, use os.path.abspath to make it absolute, like shown here.

import html
import json
import os
import sys
import typing as t
from pathlib import Path
from urllib.parse import urljoin

from docutils import nodes
from sphinx import addnodes
from sphinxawesome_theme.postprocess import Icons

if t.TYPE_CHECKING:
    from sphinx.application import Sphinx

sys.path.insert(0, os.path.abspath('../..'))

master_doc = 'index'

source_suffix = {
    '.rst': 'restructuredtext',
    '.md': 'markdown',
}

# -- Project information -----------------------------------------------------

project = 'The AT Protocol SDK'
copyright = '2023-2026 Ilya (Marshal) 🦁'
author = 'Ilya (Marshal) 🦁'

language = 'en'

# -- General configuration ---------------------------------------------------

# Add any Sphinx extension module names here, as strings. They can be
# extensions coming with Sphinx (named 'sphinx.ext.*') or your custom ones.
extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.intersphinx',
    'sphinx.ext.napoleon',
    'sphinx.ext.autosectionlabel',
    'sphinxext.opengraph',
    'sphinx_design',
    'sphinx_sitemap',
    'sphinx_reredirects',
    'sphinx_favicon',
    'myst_parser',
    'sphinxcontrib.autodoc_pydantic',
    'sphinxcontrib.googleanalytics',
    'sphinx_llm.txt',
]

templates_path = ['_templates']

# Stubs at the pre-restructure paths, so old links resolve without edge configuration.
from docs.source.redirects_map import REDIRECTS  # noqa: E402

redirects = REDIRECTS
# The default stub template has no canonical link, which leaves the old and new URLs
# competing in search results. No noindex: these are the pages whose ranking we are keeping.
redirect_html_template_file = '_templates/redirect_stub.html'

# DocSearch is credentialed. Without the credentials the site has no search at all:
# the built-in index is not built either. See disable_search_index below.
DOCSEARCH_APP_ID = os.environ.get('DOCSEARCH_APP_ID')
DOCSEARCH_API_KEY = os.environ.get('DOCSEARCH_API_KEY')
DOCSEARCH_INDEX_NAME = os.environ.get('DOCSEARCH_INDEX_NAME')

if DOCSEARCH_APP_ID and DOCSEARCH_API_KEY and DOCSEARCH_INDEX_NAME:
    extensions.append('sphinx_docsearch')
    docsearch_app_id = DOCSEARCH_APP_ID
    docsearch_api_key = DOCSEARCH_API_KEY
    docsearch_index_name = DOCSEARCH_INDEX_NAME
    docsearch_placeholder = 'Search the docs'
    docsearch_max_results_per_group = 20
    docsearch_search_parameters = {'hitsPerPage': 50}
    docsearch_missing_results_url = (
        'https://github.com/MarshalX/atproto/discussions/new?category=questions&title=${query}'
    )
else:
    print(
        '[conf.py] DocSearch env vars missing - the built-in Sphinx search will be used',
        file=sys.stderr,
    )


# Headings and labels of the included README.md, and names shared by many modules.
suppress_warnings = ['myst.header', 'autosectionlabel.*', 'ref.python']

# -- Pygments ---------------------------------------------------
pygments_style = 'friendly'
pygments_style_dark = 'monokai'

# -- MyST-Parser ---------------------------------------------------

myst_heading_anchors = 4
# https://myst-parser.readthedocs.io/en/latest/syntax/optional.html?highlight=header-anchors#code-fences-using-colons
intersphinx_mapping = {
    'python': ('https://docs.python.org/3', None),
    'pydantic': ('https://docs.pydantic.dev/latest', None),
}
# the build must not fail or hang when an inventory is unreachable
intersphinx_timeout = 10
intersphinx_disabled_reftypes = ['*.std:doc']

# Targets that cannot resolve, rather than ones that merely do not yet.
nitpick_ignore_regex = [
    # a link to a private name would point at something callers cannot use
    (r'py:.*', r'.*\._[A-Za-z]\w*(\..*)?'),
    # type variables carry no documentation of their own
    # `t` is this codebase's alias for `typing`, whose members are documented as py:data upstream,
    # which a py:class reference cannot match
    (r'py:class', r't\.[A-Za-z]+'),
    (r'py:(class|obj)', r'(.*\.)?([A-Z]|[A-Z]\w*[a-z]T)(_co)?'),
    # libraries without an object inventory in intersphinx_mapping
    (
        r'py:class',
        (
            r'(aiohttp|blacksheep|bottle|cryptography|django|falcon|fastapi|flask|httpx|litestar|ninja|pyramid'
            r'|quart|rest_framework|sanic|starlette|tornado|websockets)\..*'
        ),
    ),
    # annotated_types publishes no object inventory to link into
    (r'py:class', r'(annotated_types\.)?(Ge|Le|MaxLen|MinLen)'),
]

myst_enable_extensions = ['colon_fence', 'alert', 'strikethrough', 'deflist', 'html_image', 'gfm_autolink']

# -- Options for HTML output -------------------------------------------------

# These folders are copied to the documentation's HTML output
html_static_path = ['_static']
# robots.txt is copied to the output root as-is
html_extra_path = ['robots.txt']

html_search_language = 'en'

html_title = 'The AT Protocol SDK'
html_theme = 'sphinxawesome_theme'
html_domain_indices = False
html_copy_source = False
html_show_sourcelink = False
html_show_sphinx = False
html_permalinks_icon = Icons.permalinks_icon

html_css_files = [
    'css/custom.css',
]
html_js_files = [
    ('js/copy-page.js', {'defer': 'defer'}),
]

html_theme_options = {
    'show_prev_next': True,
    'awesome_external_links': True,
    'show_breadcrumbs': True,
    'show_scrolltop': True,
    'main_nav_links': {
        'Quickstart': 'getting-started/quickstart',
        'Guides': 'guides/index',
        'Examples': 'examples/index',
        'Custom lexicons': 'cli/custom-lexicons',
        'Models': 'models/index',
        'Changelog': 'change_log',
    },
    'logo_light': '_static/img/logo.png',
    'logo_dark': '_static/img/logo.png',
    'extra_header_link_icons': {
        'repository on GitHub': {
            'link': 'https://github.com/MarshalX/atproto',
            'icon': (
                '<svg height="16px" style="margin-top:-2px;display:inline" viewBox="0 0 45 44" '
                'fill="currentColor" xmlns="http://www.w3.org/2000/svg">'
                '<path fill-rule="evenodd" clip-rule="evenodd" '
                'd="M22.477.927C10.485.927.76 10.65.76 22.647c0 9.596 6.223 17.736 '
                '14.853 20.608 1.087.2 1.483-.47 1.483-1.047 '
                '0-.516-.019-1.881-.03-3.693-6.04 '
                '1.312-7.315-2.912-7.315-2.912-.988-2.51-2.412-3.178-2.412-3.178-1.972-1.346.149-1.32.149-1.32 '
                '2.18.154 3.327 2.24 3.327 2.24 1.937 3.318 5.084 2.36 6.321 '
                '1.803.197-1.403.759-2.36 '
                '1.379-2.903-4.823-.548-9.894-2.412-9.894-10.734 '
                '0-2.37.847-4.31 2.236-5.828-.224-.55-.969-2.759.214-5.748 0 0 '
                '1.822-.584 5.972 2.226 '
                '1.732-.482 3.59-.722 5.437-.732 1.845.01 3.703.25 5.437.732 '
                '4.147-2.81 5.967-2.226 '
                '5.967-2.226 1.185 2.99.44 5.198.217 5.748 1.392 1.517 2.232 3.457 '
                '2.232 5.828 0 '
                '8.344-5.078 10.18-9.916 10.717.779.67 1.474 1.996 1.474 4.021 0 '
                '2.904-.027 5.247-.027 '
                '5.96 0 .58.392 1.256 1.493 1.044C37.981 40.375 44.2 32.24 44.2 '
                '22.647c0-11.996-9.726-21.72-21.722-21.72" fill="currentColor"/></svg>'
            ),
        },
        'package on PyPI': {
            'link': 'https://pypi.org/project/atproto/',
            'icon': (
                '<svg height="16px" style="margin-top:-2px;display:inline" viewBox="0 0 24 24" '
                'fill="currentColor" xmlns="http://www.w3.org/2000/svg">'
                '<path d="M11.885.002c-.98.004-1.918.088-2.744.234-2.433.43-2.875 1.33-2.875 '
                '2.99v2.193h5.75v.73H4.108c-1.672 0-3.136 1.005-3.594 2.917-.528 2.19-.552 '
                '3.558 0 5.846.41 '
                '1.703 1.386 2.916 3.058 2.916h1.977v-2.628c0-1.9 1.644-3.574 3.594-3.574h5.746c1.6 '
                '0 2.875-1.315 2.875-2.92V3.226c0-1.558-1.314-2.728-2.875-2.988A17.99 17.99 0 0 0 '
                '11.885.002zM8.775 1.762c.595 0 1.08.492 1.08 1.097 0 .603-.485 1.09-1.08 '
                '1.09-.596 0-1.08-.487-1.08-1.09-.001-.606.484-1.097 1.08-1.097z"/>'
                '<path d="M19.132 6.149v2.556c0 1.982-1.68 3.651-3.595 3.651H9.79c-1.574 '
                '0-2.876 1.347-2.876 '
                '2.922v5.478c0 1.56 1.356 2.475 2.876 2.922 1.822.535 3.567.632 5.747 0 '
                '1.447-.419 2.875-1.263 '
                '2.875-2.922v-2.193H12.67v-.73h8.617c1.672 0 2.295-1.165 2.876-2.917.6-1.804.575-3.54 '
                '0-5.846-.414-1.664-1.201-2.917-2.876-2.917h-2.156zm-3.232 13.876c.596 0 1.08.486 '
                '1.08 1.09 0 .606-.484 '
                '1.097-1.08 1.097-.595 0-1.08-.491-1.08-1.097.001-.604.485-1.09 1.08-1.09z"/></svg>'
            ),
        },
    },
}

# -- Sitemap ---------------------------------------------------
sitemap_locales = [None]
sitemap_url_scheme = '{link}'
sitemap_excludes = ['llms-txt/', 'search/', 'genindex/']

# -- llms.txt and a Markdown copy of every page, such as /guides/firehose.md ----
llms_txt_override_source = 'llms-txt'
llms_txt_suffix_mode = 'url-suffix'
llms_txt_nested_enabled = False
llms_txt_full_build = True
# most of the reference is generated from lexicons, which would make up most of llms-full.txt
llms_txt_exclude = ['models/*/**', 'atproto_client/namespace', 'change_log']
LLMS_MARKDOWN_BUILDER = 'llms-markdown'

# -- Favicons ---------------------------------------------------
favicons = [
    {
        'rel': 'icon',
        'static-file': 'img/logo.png',
        'type': 'image/png',
    },
    {
        'rel': 'icon',
        'sizes': '16x16',
        'static-file': 'img/favicon-16x16.png',
        'type': 'image/png',
    },
    {
        'rel': 'icon',
        'sizes': '32x32',
        'static-file': 'img/favicon-32x32.png',
        'type': 'image/png',
    },
    {
        'rel': 'apple-touch-icon',
        'sizes': '180x180',
        'static-file': 'img/apple-touch-icon-180x180.png',
        'type': 'image/png',
    },
]

# -- Read The docs ---------------------------------------------------

# Define the canonical URL if you are using a custom domain on Read the Docs
SITE_URL = 'https://atproto.blue/'
html_baseurl = os.environ.get('READTHEDOCS_CANONICAL_URL', SITE_URL)

# Tell Jinja2 templates the build is running on Read the Docs
if os.environ.get('READTHEDOCS', '') == 'True':
    html_context = {'READTHEDOCS': True}

# -- OpenGraph ---------------------------------------------------
ogp_site_url = SITE_URL
ogp_image = f'{SITE_URL}_static/img/og-image.png'
ogp_image_alt = 'The AT Protocol SDK for Python'
ogp_custom_meta_tags = (
    '<meta property="og:locale" content="en_US">',
    '<meta name="twitter:card" content="summary_large_image">',
    '<meta property="og:image:width" content="1280">',
    '<meta property="og:image:height" content="640">',
)
ogp_social_cards = {'enable': False}
ogp_type = 'article'
ogp_enable_meta_description = True

# -- Google Analytics ---------------------------------------------------
googleanalytics_id = 'G-07PYQCJ0XP'
googleanalytics_enabled = True

autodoc_default_options = {'exclude-members': 'py_type'}
autodoc_member_order = 'bysource'
# the adapters are documented without their frameworks, which are optional
autodoc_mock_imports = [
    'aiohttp',
    'asgiref',
    'blacksheep',
    'bottle',
    'django',
    'falcon',
    'fastapi',
    'flask',
    'litestar',
    'multidict',
    'ninja',
    'pyramid',
    'quart',
    'rest_framework',
    'sanic',
    'starlette',
    'tornado',
    'werkzeug',
]

# -- Pydantic models ---------------------------------------------------
autodoc_pydantic_model_undoc_members = True
autodoc_pydantic_model_show_json = False
autodoc_pydantic_model_show_config_summary = False
autodoc_pydantic_model_show_field_summary = False
autodoc_pydantic_model_show_validator_summary = False
autodoc_pydantic_model_signature_prefix = 'class'
autodoc_pydantic_field_list_validators = False
autodoc_pydantic_field_show_alias = False
autodoc_pydantic_settings_show_json = False

autosectionlabel_prefix_document = True


def disable_search_index(app: 'Sphinx') -> None:
    """Skip building the JS search index and the page that consumes it.

    Search on the site is DocSearch, which crawls the published HTML.
    """
    from sphinx.builders.html import StandaloneHTMLBuilder

    if isinstance(app.builder, StandaloneHTMLBuilder):
        app.builder.search = False


def _get_first_paragraph(node: nodes.Node) -> str:
    for child in node.children:
        text = ' '.join(child.astext().split()) if isinstance(child, nodes.paragraph) else ''
        if text and not text.startswith('Bases: '):
            return text if text.endswith(('.', '!', '?')) else f'{text}.'

    return ''


def _describe_reference(pagename: str, title: str, doctree: nodes.document) -> str:
    """Describe a page of the reference by its first words, or by the docstring of its first object."""
    section = next(iter(doctree.findall(nodes.section)), doctree)
    objects = (desc[-1] for desc in doctree.findall(addnodes.desc) if desc['domain'] == 'py')
    text = _get_first_paragraph(section) or next(filter(None, map(_get_first_paragraph, objects)), '')
    if len(text) > 200:
        text = f'{text[:200].rsplit(" ", 1)[0]}...'

    suffix = 'Reference of the AT Protocol (Bluesky) SDK for Python.'
    # modules of the SDK itself lie directly in `models`
    if pagename.startswith('models/') and pagename.count('/') > 1:
        suffix = 'Typed Python models of this AT Protocol lexicon.'

    return f'{title}: {text} {suffix}' if text else f'{title}. {suffix}'


def _get_structured_data(
    pagename: str, page_url: str, title: str, description: str, parents: t.List[t.Dict[str, str]]
) -> t.Dict[str, t.Any]:
    """Describe the main page as a library in JSON-LD, and any other page by its breadcrumbs."""
    if pagename == master_doc:
        return {
            '@context': 'https://schema.org',
            '@type': 'SoftwareSourceCode',
            'name': 'atproto',
            'alternateName': [project, 'The AT Protocol SDK for Python', 'Bluesky SDK for Python'],
            'description': description,
            'url': SITE_URL,
            'codeRepository': 'https://github.com/MarshalX/atproto',
            'programmingLanguage': 'Python',
            'license': 'https://opensource.org/license/mit',
            'inLanguage': language,
            'author': {'@type': 'Person', 'name': 'Ilya (Marshal)', 'url': 'https://github.com/MarshalX'},
        }

    crumbs = [(project, SITE_URL)]
    crumbs.extend(
        (nodes.unescape(html.unescape(parent['title'])), urljoin(page_url, parent['link'])) for parent in parents
    )
    crumbs.append((title, page_url))
    return {
        '@context': 'https://schema.org',
        '@type': 'BreadcrumbList',
        'itemListElement': [
            {'@type': 'ListItem', 'position': position, 'name': name, 'item': url}
            for position, (name, url) in enumerate(crumbs, 1)
        ],
    }


def add_page_metadata(
    app: 'Sphinx',
    pagename: str,
    _templatename: str,
    context: t.Dict[str, t.Any],
    doctree: t.Optional[nodes.document],
) -> None:
    """Add the description, the title and JSON-LD for search engines and link previews.

    ``description`` and ``seo_title`` come from the front matter of the page.
    """
    if doctree is None:
        return

    meta: t.Dict[str, str] = context['meta'] or {}
    context['meta'] = meta

    heading = html.unescape(nodes.unescape(context.get('title', project)))
    description = meta.get('description') or _describe_reference(pagename, heading, doctree)
    title = meta.get('seo_title') or heading
    if meta.get('seo_title'):
        meta['og:title'] = title
        context['seo_title'] = title

    meta['og:description'] = description

    page_url = urljoin(SITE_URL, app.builder.get_target_uri(pagename))
    structured_data = _get_structured_data(pagename, page_url, title, description, context.get('parents') or [])
    escaped_data = json.dumps(structured_data, ensure_ascii=False).replace('</', '<\\/')

    metatags: str = context['metatags']
    context['metatags'] = (
        f'{metatags}'
        f'<meta name="description" content="{html.escape(description)}" />\n'
        f'<script type="application/ld+json">{escaped_data}</script>\n'
    )


def _get_design_components(root: nodes.Element, component: str) -> t.List[nodes.container]:
    return [node for node in root.findall(nodes.container) if node.get('design_component') == component]


def _flatten_card(card: nodes.container) -> t.List[nodes.Node]:
    """Turn a card into its title, which is a link, and its text."""
    title = next(iter(_get_design_components(card, 'card-title')), None)
    links = [node for node in card.findall(nodes.reference) if 'sd-stretched-link' in node['classes']]

    label: nodes.Element = nodes.strong(text=title.astext().strip() if title else '')
    if links:
        target = {key: links[0][key] for key in ('refuri', 'refid', 'internal') if key in links[0]}
        label = nodes.reference('', '', label, **target)

    body = next(iter(_get_design_components(card, 'card-body')), None)
    text = [child.deepcopy() for child in body.children if child is not title] if body else []
    return [nodes.paragraph('', '', label), *text]


def simplify_for_markdown(app: 'Sphinx', doctree: nodes.document, _docname: str) -> None:
    """Simplify the nodes that the Markdown builder of llms.txt loses or cannot write."""
    if app.builder.name != LLMS_MARKDOWN_BUILDER:
        return

    for node in [node for kind in (nodes.raw, nodes.meta, addnodes.toctree) for node in doctree.findall(kind)]:
        if node.parent is not None:
            node.parent.remove(node)
    for abbreviation in list(doctree.findall(nodes.abbreviation)):
        abbreviation.replace_self(nodes.Text(abbreviation.astext()))
    for caption in list(doctree.findall(nodes.caption)):
        caption.replace_self(nodes.paragraph('', '', nodes.literal(text=caption.astext())))
    for card in _get_design_components(doctree, 'card'):
        card.replace_self(_flatten_card(card))


def prepare_model_modules(_app: 'Sphinx') -> None:
    """Resolve every model module through the lazy accessor so its forward references are injected."""
    from atproto_client import models

    for alias in dir(models):
        getattr(models, alias, None)


# Napoleon reads a ``#:`` comment as ``type: description`` and splits it on the first colon, so a
# lexicon description like "Moderator review status of a subject: Open." documents "Open." with a type
# of "Moderator review status of a subject". The descriptions come from the lexicons, colons and all.
_INLINE_DOC_TYPES = frozenset({'attribute', 'data', 'property'})

_inline_docs: t.Dict[str, t.List[str]] = {}


def stash_inline_docs(_app: 'Sphinx', what: str, name: str, _obj: t.Any, _options: t.Any, lines: t.List[str]) -> None:
    """Keep the docstring of an inline attribute as it was written."""
    if what in _INLINE_DOC_TYPES:
        _inline_docs[name] = list(lines)


def restore_inline_docs(_app: 'Sphinx', what: str, name: str, _obj: t.Any, _options: t.Any, lines: t.List[str]) -> None:
    """Undo the split. Napoleon has nothing else to contribute to these object types."""
    if what not in _INLINE_DOC_TYPES:
        return

    original = _inline_docs.pop(name, None)
    if original is not None and lines != original:
        lines[:] = original


def scope_pygments_to_theme(app: 'Sphinx', exception: t.Optional[Exception]) -> None:
    """Rewrite the Pygments stylesheet so both palettes follow the theme toggle.

    The theme emits its dark palette inside ``@media (prefers-color-scheme: dark)`` while
    switching the page on an ``html.dark`` class. A reader whose system preference disagrees
    with the toggle then gets tokens from one palette over the other palette's background, and
    tokens only one palette defines leak across. Scoping both to the class removes the coupling.

    The palettes' own container background is dropped: the theme renders code on the page
    background, not in a box.
    """
    if exception is not None or app.builder.name not in ('html', 'dirhtml'):
        return

    from pygments.formatters import HtmlFormatter

    blocks = []
    for style, selector in (
        (app.config.pygments_style, 'html:not(.dark) .highlight'),
        (app.config.pygments_style_dark, 'html.dark .highlight'),
    ):
        defs: str = HtmlFormatter(style=style).get_style_defs(selector)
        blocks.append('\n'.join(line for line in defs.splitlines() if not line.startswith(f'{selector} {{')))

    (Path(app.outdir) / '_static' / 'pygments.css').write_text('\n'.join(blocks), encoding='UTF-8')


def setup(app: 'Sphinx') -> None:
    from docs.source.alias_resolver import resolve_internal_aliases, resolve_intersphinx_aliases
    from docs.source.field_documenter import FieldDocumenter

    app.add_autodocumenter(FieldDocumenter, override=True)
    app.connect('builder-inited', disable_search_index)
    app.connect('builder-inited', prepare_model_modules)
    # around Napoleon, which connects at the default priority
    app.connect('autodoc-process-docstring', stash_inline_docs, priority=400)
    app.connect('autodoc-process-docstring', restore_inline_docs, priority=600)
    app.connect('doctree-resolved', simplify_for_markdown)
    # before the OpenGraph extension, which connects at the default priority
    app.connect('html-page-context', add_page_metadata, priority=400)
    app.connect('build-finished', scope_pygments_to_theme)
    app.connect('doctree-read', resolve_internal_aliases)
    app.connect('missing-reference', resolve_intersphinx_aliases)

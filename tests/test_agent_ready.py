"""Checks for agent-readiness files. Run: python3 -m unittest discover tests"""
import json, re, unittest, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent

def read(p): return (ROOT / p).read_text(encoding='utf-8')

class AgentReady(unittest.TestCase):
    def test_homepage_raw_html_content(self):
        s = read('index.html')
        self.assertEqual(len(re.findall(r'<h1[\s>]', s)), 1)
        body = re.sub(r'<(script|style)[^>]*>.*?</\1>', '', s, flags=re.S)
        self.assertGreater(len(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', body))), 500)

    def test_json_ld(self):
        s = read('index.html')
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, flags=re.S)
        self.assertEqual(len(blocks), 1)
        data = json.loads(blocks[0])
        self.assertEqual(data['@context'], 'https://schema.org')
        types = {n['@type'] for n in data['@graph']}
        self.assertTrue({'Organization', 'WebSite', 'SoftwareApplication', 'FAQPage'} <= types)
        app = next(n for n in data['@graph'] if n['@type'] == 'SoftwareApplication')
        self.assertEqual(app['name'], 'My Ikaria')
        self.assertEqual(app['offers']['price'], '0')
        faq = next(n for n in data['@graph'] if n['@type'] == 'FAQPage')
        page_q = re.findall(r'<details><summary>(.*?)</summary>', s)
        self.assertEqual(len(faq['mainEntity']), len(page_q))

    def test_keywords_terms_on_page(self):
        s = read('index.html')
        kw = re.search(r'<meta name="keywords" content="([^"]+)"', s).group(1)
        self.assertIn('nutrition coaching app', kw)
        page = re.sub(r'<[^>]+>', ' ', s).lower()
        for term in [k.strip() for k in kw.split(',')]:
            self.assertIn(term.lower().replace(' app', ''), page, term)
        self.assertIn('My Ikaria', re.search(r'<title>([^<]+)</title>', s).group(1))

    def test_markdown_copy(self):
        md = read('index.md')
        self.assertTrue(md.startswith('# '))
        self.assertGreater(len(md), 500)
        self.assertNotIn('<', re.sub(r'`[^`]*`', '', md).replace('<br>', ''))
        self.assertIn('href="/index.md"', read('index.html'))

    def test_llms_txt_format(self):
        t = read('llms.txt').splitlines()
        self.assertTrue(t[0].startswith('# '))
        self.assertTrue(any(l.startswith('> ') for l in t))
        links = [l for l in t if l.startswith('- [')]
        self.assertGreaterEqual(len(links), 3)
        for l in links:
            self.assertRegex(l, r'^- \[[^\]]+\]\(https://[^)]+\)(: .+)?$')

    def test_llms_when_to_use(self):
        t = read('llms.txt')
        self.assertIn('\n## When to use\n', t)
        sec = t.split('## When to use', 1)[1].split('\n## ', 1)[0]
        self.assertIn('https://ikariamethod.com/#join', sec)
        self.assertGreaterEqual(sec.count('\n- '), 3)
        self.assertLess(t.index('## When to use'), t.index('## Main pages'))

    def test_404_points_to_guides(self):
        s = read('404.html')
        self.assertIn('/llms.txt', s)
        self.assertNotIn('peptide', s.lower())

    def test_no_peptide_marketing_on_homepage(self):
        for f in ('index.html', 'index.md', 'llms.txt'):
            self.assertNotIn('peptide', read(f).lower(), f)

    def test_homepage_metadata(self):
        s = read('index.html')
        self.assertIn('<html lang="en">', s)
        self.assertIn('<link rel="canonical" href="https://ikariamethod.com/">', s)
        self.assertIn('<meta property="og:image"', s)
        self.assertIn('<meta property="og:type"', s)

    def test_headings_never_skip_a_level(self):
        s = re.sub(r'<(script|style|template)[^>]*>.*?</\1>', '', read('index.html'), flags=re.S)
        levels = [int(n) for n in re.findall(r'<h([1-6])[\s>]', s)]
        for prev, cur in zip(levels, levels[1:]):
            self.assertLessEqual(cur, prev + 1, f'h{prev} followed by h{cur}')

    def test_sitemap(self):
        import subprocess, sys, xml.etree.ElementTree as ET
        r = subprocess.run([sys.executable, 'tools/build_sitemap.py', '--check'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        ns = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
        root = ET.parse(ROOT / 'sitemap.xml').getroot()
        locs = [u.find(ns + 'loc').text for u in root]
        self.assertEqual(locs[0], 'https://ikariamethod.com/')
        for page in ['about/', 'contact/', 'privacy/', 'terms/']:
            self.assertIn('https://ikariamethod.com/' + page, locs)
        for u in root:
            self.assertRegex(u.find(ns + 'lastmod').text, r'^\d{4}-\d{2}-\d{2}$')
        for loc in locs:  # nothing marked noindex is listed
            rel = loc.replace('https://ikariamethod.com/', '') + 'index.html'
            self.assertNotIn('noindex', read(rel))
        self.assertIn('Sitemap: https://ikariamethod.com/sitemap.xml', read('robots.txt'))

    def test_trust_pages(self):
        for page in ['about', 'contact', 'privacy']:
            s = read(f'{page}/index.html')
            main = re.search(r'<main>(.*?)</main>', s, flags=re.S).group(1)
            self.assertGreaterEqual(len(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', main)).strip()), 500, page)
            self.assertNotIn('peptide', main.lower(), page)
        self.assertIn('support@ikariamethod.com', read('contact/index.html'))
        home = read('index.html')
        self.assertIn('href="/about/"', home)
        self.assertIn('href="/contact/"', home)

    def test_no_training_app_login_link(self):
        # The training app's sign-in page has no text without JavaScript, so the site doesn't link to it.
        self.assertNotIn('training.ikariamethod.com/login', read('index.html'))


class MarkdownCopiesTest(unittest.TestCase):
    def test_markdown_copies_current(self):
        import subprocess, sys
        r = subprocess.run([sys.executable, str(ROOT / 'tools' / 'build_markdown.py'), '--check'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_pages_link_their_markdown(self):
        for p in ('about', 'contact', 'privacy', 'start', 'terms'):
            self.assertIn(f'href="/{p}/index.md"', (ROOT / p / 'index.html').read_text())

    def test_middleware_blocks_repo_folders(self):
        js = (ROOT / 'functions' / '_middleware.js').read_text()
        self.assertIn('tools|tests|functions', js)

if __name__ == '__main__':
    unittest.main()

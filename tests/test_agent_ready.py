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

if __name__ == '__main__':
    unittest.main()

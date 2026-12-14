"""Catalogue public sources, checking robots first. Does not download textbooks."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser
import httpx
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
UA = 'DarsAI-SourceAudit/1.0'
CATALOGUE = 'https://moe.gov.af/dr/كتب-نصاب-تعليمى'


def allowed(client, url):
    host = '{0.scheme}://{0.netloc}'.format(urlsplit(url))
    r = client.get(host + '/robots.txt')
    r.raise_for_status()  # Fail closed on unavailable policy.
    robot = RobotFileParser()
    robot.parse(r.text.splitlines())
    (ROOT / 'data' / (urlsplit(url).hostname + '-robots.txt')).write_text(r.text, encoding='utf-8')
    return robot.can_fetch(UA, url)


def main():
    with httpx.Client(headers={'User-Agent': UA}, timeout=45, follow_redirects=False) as client:
        if not allowed(client, CATALOGUE):
            raise RuntimeError('Catalogue crawling disallowed')
        r = client.get(CATALOGUE)
        r.raise_for_status()
        (ROOT / 'data/catalogue.html').write_text(r.text, encoding='utf-8')
        soup = BeautifulSoup(r.text, 'html.parser')
        robot = RobotFileParser()
        robot.parse((ROOT / 'data/moe.gov.af-robots.txt').read_text(encoding='utf-8').splitlines())
        links = {}
        for a in soup.select('a[href]'):
            url = urljoin(CATALOGUE, a['href'])
            name = urlsplit(url).path.rsplit('/', 1)[-1]
            if name.startswith(('G12-Dr-', 'G12-Ps-English')) and name.lower().endswith('.pdf'):
                links[name] = (a.get_text(' ', strip=True), url)
        books = []
        for name, (title, url) in sorted(links.items()):
            subject = name.removesuffix('.pdf').split('-', 2)[2]
            books.append({'id': subject.lower().replace('_', '-'), 'title': title, 'grade': 12,
                'catalogue_language': 'Dari', 'language_verified': False,
                'language_note': 'English link filename is G12-Ps-English; edition/language requires review.' if 'English' in name else 'Listed in the official Dari catalogue; PDF not yet reviewed.',
                'source_url': url, 'catalogue_url': CATALOGUE,
                'robots_allowed_at_research': robot.can_fetch(UA, url),
                'licensing_status': 'permission_required',
                'licensing_note': 'Sampled official 1398 textbook reserves printing, distribution and sale to Ministry. No affirmative license for app redistribution or RAG established.',
                'license_evidence_url': 'https://www.moe.gov.af/sites/default/files/2020-03/G12-Dr-Math.pdf',
                'license_evidence_pdf_page': 4,
                'approved_for_rag': False, 'approved_for_distribution': False,
                'permission_evidence': None, 'sha256': None, 'edition': None,
                'verification': {'authenticity': 'official_catalogue_link', 'grade': None, 'language': None, 'edition': None, 'complete': False},
                'status': 'not_downloaded_pending_permission'})
        report = {'researched_at': datetime.now(timezone.utc).isoformat(), 'books': books,
            'alternate_catalogue': 'https://nexa.gov.af/fa/kankor-resource',
            'notes': ['NEXA provides public download links; no affirmative reuse license established.',
                      '1398 editions appear in official sources; current curriculum equivalence is not verified.',
                      'No textbook is bundled or indexed without permission and page-level review.',
                      'Catalogue completeness is distinct from document completeness.']}
        (ROOT / 'data/textbook_sources.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'Recorded {len(books)} official Grade 12 links. No PDFs downloaded.')


if __name__ == '__main__':
    main()
